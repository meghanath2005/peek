"""Export the saved notebook results as PNG figures."""

import base64
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PLOTS = DOCS / "plots"
REPORTS = (
    (
        ROOT / "02_MetaLens_Experiments.ipynb",
        {
            "title=\"Cohort selection\"": "cohort-selection.png",
            "ranked = comparison_table": "model-comparison.png",
            "ConfusionMatrixDisplay.from_predictions": "confusion-matrix.png",
            "def net_benefit(": "model-evaluation.png",
            "def explain_decision(": "individual-explanations.png",
            "top_shap.plot.barh(": "shap-feature-importance.png",
            "Calibration across survey cycles": "temporal-calibration.png",
            "Lowering the threshold from 0.50": "threshold-tradeoffs.png",
        },
    ),
    (
        ROOT / "01_Baseline.ipynb",
        {"importance.nlargest(10)": "baseline-feature-importance.png"},
    ),
)


def export_plot(notebook, source_marker, filename):
    plots = [
        output["data"]["image/png"]
        for cell in notebook.cells
        if cell.cell_type == "code" and source_marker in cell.source
        for output in cell.get("outputs", [])
        if "image/png" in output.get("data", {})
    ]
    if len(plots) != 1:
        raise ValueError(f"Expected one saved plot for {filename}, got {len(plots)}.")
    (PLOTS / filename).write_bytes(base64.b64decode(plots[0]))


def main():
    PLOTS.mkdir(parents=True, exist_ok=True)
    for path, plots in REPORTS:
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        for marker, plot in plots.items():
            export_plot(notebook, marker, plot)


if __name__ == "__main__":
    main()
