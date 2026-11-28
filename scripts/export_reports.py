"""Export the saved notebook results as HTML and PNG files."""

import base64
from pathlib import Path

import nbformat
from nbconvert import HTMLExporter

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PLOTS = DOCS / "plots"
REPORTS = (
    (
        ROOT / "MetaLens_Experiments.ipynb", "index.html",
        "MetaLens experimental report",
        {
            "title=\"Cohort selection\"": "cohort-selection.png",
            "ranked = comparison_table": "model-comparison.png",
            "ConfusionMatrixDisplay.from_predictions": "confusion-matrix.png",
            "def net_benefit(": "model-evaluation.png",
            "top_shap.plot.barh(": "shap-feature-importance.png",
        },
    ),
    (
        ROOT / "notebooks" / "Mini_Clg.ipynb", "baseline.html",
        "MetaLens baseline experiment",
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
    exporter = HTMLExporter(template_name="lab", sanitize_html=True)
    for path, filename, title, plots in REPORTS:
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        for cell in notebook.cells:
            cell.metadata.get("jupyter", {}).pop("source_hidden", None)
        document, _ = exporter.from_notebook_node(notebook, resources={"metadata": {"name": title}})
        (DOCS / filename).write_text(document, encoding="utf-8")
        (ROOT / f"{path.stem}.html").write_text(document, encoding="utf-8")
        for marker, plot in plots.items():
            export_plot(notebook, marker, plot)


if __name__ == "__main__":
    main()
