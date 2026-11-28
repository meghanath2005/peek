"""Local research dashboard. Run the full experiment before starting the server."""

from functools import lru_cache
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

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
    model, _ = assets()
    columns = list(model["background"].columns)
    if set(values) != set(columns):
        raise HTTPException(422, "Supply exactly the 18 raw measurements shown.")
    for key in columns:
        value = values[key]
        lo, hi = model["limits"][key]
        if not np.isfinite(value) or not lo <= value <= hi:
            raise HTTPException(422, f"{key} must be within the training range {lo:g} to {hi:g}.")
        if key in model["categories"] and value not in model["categories"][key]:
            raise HTTPException(422, f"{key} must be one of {model['categories'][key]}.")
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


@app.get("/", response_class=HTMLResponse)
def home():
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MetaLens | Action Cards</title><style>
*{box-sizing:border-box}body{background:#f5f6f2;color:#193435;margin:0;font:16px/1.55 system-ui,sans-serif}
main{max-width:920px;margin:auto;padding:3rem 1.3rem}h1{font:2.8rem Georgia,serif;margin:0}h2{font-size:1.25rem}
article,details{padding:1.4rem;background:white;border:1px solid #c9d6d1;border-radius:8px;margin:1rem 0}
select,input,button{padding:.5rem;font:inherit}button{background:#155b59;color:white;border:0;border-radius:4px;cursor:pointer}
ul{padding-left:1.2rem}#inputs{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:.7rem;margin:1rem 0}
label input{display:block;width:100%}strong{color:#155b59}summary{cursor:pointer}</style>
<main><h1>MetaLens Action Cards</h1><p>Explore a research model for CAP-defined steatosis in NHANES adults.</p>
<label>Study case <select id="cases"></select></label><article aria-live="polite"><h2 id="decision"></h2>
<p id="reference"></p><h2>Largest contributions</h2><ul id="factors"></ul><p id="scenario"></p></article>
<details><summary>Edit measurements and score an example</summary><p>Use NHANES units and category codes.
The model accepts values within its training range.</p><form id="form"><div id="inputs"></div>
<button>Calculate research score</button></form></details><p id="status" role="status"></p></main>
<script>
const el=id=>document.getElementById(id), pct=n=>(100*n).toFixed(1)+'%';
let dataset;
const units={BMXBMI:'kg/m²',BMXWAIST:'cm',RIDAGEYR:'years',LBXGH:'%',LBXSAL:'g/dL',LBXPLTSI:'10³/µL',
 LBXGLU:'mg/dL',LBXTR:'mg/dL',LBDHDD:'mg/dL',LBXSCH:'mg/dL',LBXSUA:'mg/dL',LBXSTB:'mg/dL',
 LBXSATSI:'U/L',LBXSASSI:'U/L',LBXSGTSI:'U/L'};
function show(c){
 el('decision').textContent=(c.probability>=.5?'Positive':'Negative')+' · '+pct(c.probability);
 el('reference').textContent='Decision threshold 50%. Training reference '+pct(c.reference)+'.';
 el('factors').replaceChildren(...c.factors.map(f=>{let li=document.createElement('li');
 li.textContent=f.name+' ('+f.value+'): '+(f.pp>=0?'+':'')+f.pp.toFixed(1)+' percentage points';return li}));
 const s=c.scenario; el('scenario').textContent=s?'DiCE simulation: BMI '+s['BMI before']+' → '+s['BMI after']+
 ', waist '+s['Waist cm before']+' → '+s['Waist cm after']+' cm. Simulated score '+pct(s['Simulated probability'])+'.':'';
}
function selectCase(){const c=dataset.cards[Number(el('cases').value)];show(c);el('status').textContent='';
 el('inputs').replaceChildren(...Object.entries(c.raw).map(([k,v])=>{let label=document.createElement('label');
 label.textContent=(dataset.labels[k]||k)+(units[k]?' ('+units[k]+')':'');let input=document.createElement('input');
 input.name=k;input.type='number';input.step='any';input.required=true;input.value=v;label.append(input);return label}));}
fetch('/api/cards').then(async r=>{if(!r.ok)throw Error((await r.json()).detail);return r.json()}).then(d=>{
 dataset=d;d.cards.forEach((c,i)=>el('cases').add(new Option(c.id,i)));selectCase()}).catch(e=>el('status').textContent=e.message);
el('cases').onchange=selectCase;
el('form').onsubmit=async e=>{e.preventDefault();const button=e.target.querySelector('button');button.disabled=true;
 el('status').textContent='Calculating…';try{const values=Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)]));
 const r=await fetch('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(values)});
 const data=await r.json();if(!r.ok)throw Error(data.detail);show(data);el('status').textContent='Updated for the edited measurements.'}
 catch(err){el('status').textContent=err.message}finally{button.disabled=false}};
</script></html>"""
