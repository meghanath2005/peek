"""Local research dashboard. Run the full experiment before starting the server."""

from functools import lru_cache
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from analysis_api import build_analysis_router, validate_values
from accounts import router as accounts_router

from metabolic_features import add_biomarkers

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "research_outputs"
app = FastAPI(title="MetaLens research cards")


@lru_cache
def assets():
    if not (OUTPUT / "model.joblib").exists() or not (OUTPUT / "cards.json").exists():
        raise HTTPException(503, "Run 02_MetaLens_Experiments.ipynb first.")
    return joblib.load(OUTPUT / "model.joblib"), json.loads((OUTPUT / "cards.json").read_text())


@app.get("/api/cards")
def cards():
    model, examples = assets()
    return {"cards": examples, "labels": model["labels"]}


@app.post("/api/predict")
def predict(values: dict[str, float]):
    model, examples = assets()
    validate_values(values, model, examples)
    columns = list(model["background"].columns)
    frame = pd.DataFrame([values], columns=columns)

    def score(data):
        raw = pd.DataFrame(data, columns=columns)
        return model["model"].predict_proba(add_biomarkers(raw)[model["features"]])[:, 1]

    probability = float(score(frame)[0])
    explanation = shap.PermutationExplainer(score, model["background"], seed=42)(
        frame, max_evals=8 * (2 * len(columns) + 1), silent=True,
    )
    contributions = explanation.values[0]
    reference = float(explanation.base_values[0])
    np.testing.assert_allclose(reference + contributions.sum(), probability, atol=1e-6)
    factors = [{"name": model["labels"].get(columns[i], columns[i]), "value": values[columns[i]],
                "pp": float(100 * contributions[i])} for i in np.argsort(-np.abs(contributions))[:5]]
    return {"probability": probability, "reference": reference, "factors": factors, "scenario": None}


app.include_router(build_analysis_router(assets))
app.include_router(accounts_router)
app.mount("/ui", StaticFiles(directory=ROOT / "web"), name="ui")


@app.get("/")
def home():
    return FileResponse(ROOT / "web" / "index.html")

