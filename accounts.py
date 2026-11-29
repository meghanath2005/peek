"""Local MetaLens accounts and immutable research dataset versions."""

import csv
import hashlib
import hmac
import io
import math
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DB = ROOT / "research_outputs" / "workspace.sqlite3"
router = APIRouter()
COOKIE = "metalens_session"
COLUMNS = set("RIDAGEYR RIAGENDR RIDRETH3 BMXBMI BMXWAIST LBXGLU LBXGH LBXTR LBDHDD LBXSCH LBXSATSI LBXSASSI LBXSGTSI LBXSUA LBXSTB LBXSAL LBXPLTSI Diabetes_Status".split())
MAX_BYTES = 2_000_000


@contextmanager
def database():
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
          password TEXT NOT NULL, role TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(
          token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users ON DELETE CASCADE, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS datasets(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE, version INTEGER NOT NULL,
          rows INTEGER NOT NULL, contents BLOB NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
          active INTEGER NOT NULL DEFAULT 0, UNIQUE(name,version));
        """)
        with db:
            yield db
    finally:
        db.close()


def encode(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + digest.hex()


class Login(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,48}$")
    password: str = Field(min_length=1, max_length=256)


class NewUser(Login):
    password: str = Field(min_length=10, max_length=256)
    role: Literal["clinician", "admin"]


class UserChange(BaseModel):
    role: Literal["clinician", "admin"]
    password: str | None = Field(default=None, min_length=10, max_length=256)


def create_user(db, user):
    try:
        db.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                   (user.username, encode(user.password), user.role))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username is already in use.")


def token_hash(request):
    token = request.cookies.get(COOKIE, "")
    return hashlib.sha256(token.encode()).hexdigest()


def local_request(request):
    loopback = {"127.0.0.1", "::1"}
    return (request.client is not None and request.client.host in loopback
            and request.url.hostname in loopback | {"localhost"})


def current(request):
    with database() as db:
        entry = db.execute("""SELECT u.id,u.username,u.role FROM users u JOIN sessions s
                            ON s.user_id=u.id WHERE s.token=? AND s.expires>?""",
                           (token_hash(request), time.time())).fetchone()
    if entry and (entry["role"] != "super_admin" or local_request(request)):
        return dict(entry)
    return None


def require_user(request: Request):
    user = current(request)
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


def admin(user=Depends(require_user)):
    if user["role"] not in {"admin", "super_admin"}:
        raise HTTPException(403, "Administrator access is required.")
    return user


@router.get("/admin", include_in_schema=False)
def admin_page():
    return FileResponse(ROOT / "web" / "admin.html")


@router.get("/super-admin", include_in_schema=False)
def super_admin_page(request: Request):
    if not local_request(request):
        raise HTTPException(404)
    return FileResponse(ROOT / "web" / "admin.html")


@router.get("/api/session")
def session(request: Request):
    with database() as db:
        initialized = bool(db.execute("SELECT 1 FROM users LIMIT 1").fetchone())
        super_initialized = local_request(request) and bool(db.execute(
            "SELECT 1 FROM users WHERE role='super_admin' LIMIT 1"
        ).fetchone())
    return {"user": current(request), "initialized": initialized, "super_initialized": super_initialized}


@router.post("/api/session")
def signin(login: Login, request: Request, response: Response):
    return start_session(login, request, response)


@router.post("/api/super-admin/session")
def super_signin(login: Login, request: Request, response: Response):
    if not local_request(request):
        raise HTTPException(404)
    return start_session(login, request, response, super_only=True)


def start_session(login, request, response, super_only=False):
    with database() as db:
        row = db.execute("SELECT * FROM users WHERE username=?", (login.username,)).fetchone()
        stored = row["password"] if row else ("0" * 32 + ":" + "0" * 128)
        valid_password = hmac.compare_digest(stored, encode(login.password, stored.split(":")[0]))
        if not valid_password or not row or (row["role"] == "super_admin") != super_only:
            raise HTTPException(401, "Username or password is incorrect.")
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=? OR token=?", (time.time(), token_hash(request)))
        db.execute("INSERT INTO sessions VALUES(?,?,?)",
                   (hashlib.sha256(token.encode()).hexdigest(), row["id"], time.time() + 28800))
        response.set_cookie(COOKIE, token, max_age=28800, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https")
        return {"id": row["id"], "username": row["username"], "role": row["role"]}


@router.delete("/api/session")
def signout(request: Request, response: Response):
    with database() as db:
        db.execute("DELETE FROM sessions WHERE token=?", (token_hash(request),))
    response.delete_cookie(COOKIE)
    return {"signed_out": True}


@router.get("/api/admin/users")
def users(actor=Depends(admin)):
    with database() as db:
        return [dict(u) for u in db.execute(
            "SELECT id,username,role FROM users WHERE role != 'super_admin' OR id = ? ORDER BY username",
            (actor["id"],),
        )]


@router.post("/api/admin/users", status_code=201)
def add(user: NewUser, actor=Depends(admin)):
    with database() as db:
        create_user(db, user)
    return {"created": user.username}


@router.put("/api/admin/users/{uid}")
def modify(uid: int, changes: UserChange, actor=Depends(admin)):
    if uid == actor["id"] and changes.role != "admin":
        raise HTTPException(409, "Keep your own administrator role.")
    with database() as db:
        if not db.execute("UPDATE users SET role=? WHERE id=? AND role!='super_admin'", (changes.role, uid)).rowcount:
            raise HTTPException(404, "User does not exist.")
        if changes.password:
            db.execute("UPDATE users SET password=? WHERE id=?", (encode(changes.password), uid))
        db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    return {"updated": uid}


@router.delete("/api/admin/users/{uid}")
def remove(uid: int, actor=Depends(admin)):
    if uid == actor["id"]:
        raise HTTPException(409, "Your signed-in account must stay active.")
    with database() as db:
        if not db.execute("DELETE FROM users WHERE id=? AND role!='super_admin'", (uid,)).rowcount:
            raise HTTPException(404, "User does not exist.")
    return {"deleted": uid}


@router.get("/api/admin/datasets")
def versions(actor=Depends(admin)):
    with database() as db:
        return [dict(r) for r in db.execute("SELECT id,name,version,rows,created,active FROM datasets ORDER BY id DESC")]


@router.post("/api/admin/datasets", status_code=201)
async def upload(request: Request, name: str, actor=Depends(admin)):
    name = name.strip()
    if not 1 <= len(name) <= 64:
        raise HTTPException(422, "Choose a dataset name of 1 to 64 characters.")
    contents = bytearray()
    async for chunk in request.stream():
        if len(contents) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "CSV limit is 2 MB.")
        contents.extend(chunk)
    try:
        reader = csv.reader(io.StringIO(contents.decode("utf-8-sig")), strict=True)
        header = next(reader, [])
        if len(header) != len(COLUMNS) or set(header) != COLUMNS:
            raise ValueError("Use exactly the 18 NHANES measurement columns from the template.")
        rows = 0
        for row in reader:
            rows += 1
            if len(row) != len(header) or not all(math.isfinite(float(v)) for v in row):
                raise ValueError("Each row must contain 18 finite numeric values.")
        if not rows:
            raise ValueError("Include at least one data row.")
    except (ValueError, csv.Error) as error:
        raise HTTPException(422, str(error))
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM datasets WHERE name=?", (name,)).fetchone()[0]
        db.execute("INSERT INTO datasets(name,version,rows,contents) VALUES(?,?,?,?)",
                   (name, version, rows, bytes(contents)))
    return {"name": name, "version": version, "rows": rows}


@router.post("/api/admin/datasets/{dataset_id}/activate")
def activate(dataset_id: int, actor=Depends(admin)):
    with database() as db:
        db.execute("UPDATE datasets SET active=0")
        if not db.execute("UPDATE datasets SET active=1 WHERE id=?", (dataset_id,)).rowcount:
            raise HTTPException(404, "Dataset version does not exist.")
    return {"active": dataset_id}


@router.get("/api/admin/datasets/{dataset_id}/csv")
def download(dataset_id: int, actor=Depends(admin)):
    with database() as db:
        item = db.execute("SELECT contents FROM datasets WHERE id=?", (dataset_id,)).fetchone()
    if not item:
        raise HTTPException(404, "Dataset version does not exist.")
    return Response(item["contents"], media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="dataset-{dataset_id}.csv"'})


if __name__ == "__main__":
    import argparse
    import getpass

    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["create-admin", "create-super-admin"])
    parser.add_argument("username")
    args = parser.parse_args()
    password = getpass.getpass("Administrator password (at least 10 characters): ")
    if password != getpass.getpass("Confirm password: "):
        parser.exit(1, "Passwords differ.\n")
    login = Login(username=args.username, password=password)
    if len(password) < 10:
        parser.exit(1, "Use a password of at least 10 characters.\n")
    role = "super_admin" if args.command == "create-super-admin" else "admin"
    with database() as db:
        try:
            db.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                       (login.username, encode(login.password), role))
        except sqlite3.IntegrityError:
            parser.exit(1, "Username is already in use.\n")
    print(f"Administrator created. Open /{args.command.removeprefix('create-')} to sign in.")
