"""Notebook-aligned scores, single-record import and calibrated what-if experiments."""

import csv
import io
import math

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from scipy.special import expit

from metabolic_features import add_biomarkers


UNITS = {
    "RIDAGEYR": "years", "BMXBMI": "kg/m²", "BMXWAIST": "cm", "LBXGH": "%",
    "LBXSAL": "g/dL", "LBXPLTSI": "10³/µL", "LBXGLU": "mg/dL",
    "LBXTR": "mg/dL", "LBDHDD": "mg/dL", "LBXSCH": "mg/dL", "LBXSUA": "mg/dL",
    "LBXSTB": "mg/dL", "LBXSATSI": "U/L", "LBXSASSI": "U/L", "LBXSGTSI": "U/L",
}


class CSVRecord(BaseModel):
    csv: str = Field(min_length=1, max_length=32_768)


class Scenario(BaseModel):
    values: dict[str, float]
    bmi: float
    waist: float


def in_range(key, value, model):
    limits = model["limits"][key]
    return math.isfinite(value) and limits["min"] <= value <= limits["max"]


def validate_values(values, model, examples=()):
    columns = list(model["background"].columns)
    if set(values) != set(columns):
        raise HTTPException(422, "Supply one value for each of the 18 NHANES measurement columns.")
    # Some held-out examples naturally exceed a training maximum. Preserve known study rows.
    archived = any(values == card["raw"] for card in examples)
    for key in columns:
        if not archived and not in_range(key, values[key], model):
            lo, hi = model["limits"][key]
            raise HTTPException(422, f"{key} must be between {lo:g} and {hi:g}.")
        if key in model["categories"] and values[key] not in model["categories"][key]:
            raise HTTPException(422, f"Unsupported category for {key}.")


def probabilities(records, model):
    raw = pd.DataFrame.from_records(records, columns=model["background"].columns)
    engineered = add_biomarkers(raw)[model["features"]]
    return model["model"].predict_proba(engineered)[:, 1]


def comparison(before, after, initial, updated):
    return {
        "baseline": float(before), "probability": float(after),
        "delta_pp": float(100 * (after - before)),
        "crossed": bool((after >= 0.5) != (before >= 0.5)),
        "checks": {
            "BMI and waist did not increase": updated["BMXBMI"] <= initial["BMXBMI"]
            and updated["BMXWAIST"] <= initial["BMXWAIST"],
            "At least one measurement changed": initial != updated,
        },
    }


def build_analysis_router(assets):
    router = APIRouter(prefix="/api")

    @router.get("/features")
    def features():
        model, _ = assets()
        fields = []
        for key in model["background"].columns:
            lo, hi = model["limits"][key]
            codes = model["categories"].get(key)
            fields.append({
                "key": key, "label": model["labels"].get(key, key), "unit": UNITS.get(key, ""),
                "min": float(lo), "max": float(hi),
                "choices": [int(code) for code in codes] if codes is not None else None,
            })
        return {"features": fields}

    @router.post("/import")
    def import_record(payload: CSVRecord):
        model, _ = assets()
        try:
            rows = [r for r in csv.reader(io.StringIO(payload.csv.lstrip("\ufeff")), strict=True) if r]
            if len(rows) != 2:
                raise ValueError("Include a header and exactly one data row.")
            headers = [name.strip() for name in rows[0]]
            if len(set(headers)) != len(headers) or len(headers) != len(rows[1]):
                raise ValueError("Check the column names and number of values.")
            values = dict(zip(headers, map(float, rows[1])))
        except (csv.Error, ValueError) as exc:
            raise HTTPException(422, "Invalid single-record CSV. Check the header and numeric fields.") from exc
        validate_values(values, model)
        return {"values": values}

    @router.post("/benchmarks")
    def benchmarks(values: dict[str, float]):
        model, examples = assets()
        validate_values(values, model, examples)
        logit = (0.953 * math.log(values["LBXTR"]) + 0.139 * values["BMXBMI"]
                 + 0.718 * math.log(values["LBXSGTSI"]) + 0.053 * values["BMXWAIST"] - 15.745)
        hsi = (8 * values["LBXSATSI"] / values["LBXSASSI"] + values["BMXBMI"]
               + 2 * (values["RIAGENDR"] == 2) + 2 * values["Diabetes_Status"])
        return {"fli": float(100 * expit(logit)), "hsi": hsi}

    @router.post("/simulate")
    def simulate(scenario: Scenario):
        model, examples = assets()
        values = scenario.values
        validate_values(values, model, examples)
        edits = {"BMXBMI": scenario.bmi, "BMXWAIST": scenario.waist}
        for key, value in edits.items():
            if value != values[key] and not in_range(key, value, model):
                raise HTTPException(422, f"Select a {key} within the training range.")
        updated = {**values, **edits}
        before, after = probabilities([values, updated], model)
        return comparison(before, after, values, updated)

    @router.post("/generate")
    def generate(values: dict[str, float]):
        model, examples = assets()
        validate_values(values, model, examples)
        before = probabilities([values], model)[0]
        if before < 0.5:
            return {"found": False, "message": "This baseline is already below the 50% threshold."}
        # Search a bounded grid, scored by the frozen classifier. These research edits use
        # relative displacement for ordering. The notebook's DiCE and GAS are separate.
        candidates = []
        for bmi_reduction in np.linspace(0, 0.2, 11):
            for waist_reduction in np.linspace(0, 0.2, 11):
                edits = {key: round(values[key] * (1 - reduction), 1) if reduction else values[key]
                         for key, reduction in (("BMXBMI", bmi_reduction), ("BMXWAIST", waist_reduction))}
                if all(in_range(k, v, model) or v == values[k] for k, v in edits.items()):
                    candidates.append({**values, **edits})
        scores = probabilities(candidates, model)
        eligible = [i for i, score in enumerate(scores) if score < 0.5]
        if not eligible:
            return {"found": False, "message": "No threshold crossing on the 0–20% reduction grid."}
        def distance(i):
            return sum(abs(candidates[i][key] / values[key] - 1) for key in ("BMXBMI", "BMXWAIST"))
        best = min(eligible, key=distance)
        updated = candidates[best]
        return {"found": True, "method": "Bounded research grid search", "bmi": updated["BMXBMI"],
                "waist": updated["BMXWAIST"], **comparison(before, scores[best], values, updated)}

    return router
