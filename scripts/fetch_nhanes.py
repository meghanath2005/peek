"""Download the public NHANES inputs for the MetaLens notebook."""

import argparse
import os
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

BASE_URL = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles"
FILENAMES = (
    "P_DEMO.xpt", "P_BMX.XPT", "P_GLU.XPT", "P_GHB.xpt", "P_TRIGLY.xpt",
    "P_HDL.xpt", "P_CBC.xpt", "P_BIOPRO.xpt", "P_LUX.xpt", "P_DIQ.xpt",
    "P_ALQ.xpt", "P_HEPBD.xpt", "P_HEPC.xpt",
)
XPT_HEADER = b"HEADER RECORD*******LIBRARY HEADER RECORD"


def is_xpt(path):
    with path.open("rb") as stream:
        return stream.read(len(XPT_HEADER)) == XPT_HEADER


def download(filename, directory, base_url=BASE_URL):
    target = directory / filename
    if target.exists():
        if not is_xpt(target):
            raise ValueError(f"{target} already exists and has an invalid XPT header.")
        print(f"Already present: {filename}")
        return

    temporary = None
    try:
        with urlopen(f"{base_url}/{filename}", timeout=60) as response:
            with NamedTemporaryFile(dir=directory, delete=False) as stream:
                temporary = Path(stream.name)
                shutil.copyfileobj(response, stream)
        if not is_xpt(temporary):
            raise ValueError(f"CDC returned an invalid XPT response for {filename}.")
        os.replace(temporary, target)
        print(f"Downloaded: {filename}")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--destination", type=Path,
        default=Path(__file__).resolve().parents[1] / "NHANES",
    )
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    for filename in FILENAMES:
        download(filename, args.destination)
    later = args.destination / "2021-2023"
    later.mkdir(exist_ok=True)
    for stem in ("DEMO", "BMX", "GLU", "GHB", "TRIGLY", "HDL", "CBC", "BIOPRO", "LUX", "DIQ"):
        download(f"{stem}_L.xpt", later, BASE_URL.replace("/2017/", "/2021/"))


if __name__ == "__main__":
    main()
