# peek | MetaLens experiments

Can routine metabolic measurements predict CAP-defined liver steatosis, and which measurements explain a positive or negative prediction?

## Notebook workflow

Read the notebooks in this order. Each runs independently and includes its saved tables and figures.

| Order | Notebook | Workflow | Outputs |
| --- | --- | --- | --- |
| 01 | [Baseline](01_Baseline.ipynb) | Merge NHANES data → build the adult cohort → train three classifiers → evaluate on held-out adults | Model performance table and Random Forest feature-importance plot |
| 02 | [MetaLens experiments](02_MetaLens_Experiments.ipynb) | Refine the cohort → tune and calibrate five models → compare with clinical scores → explain individual predictions | Cohort audit, model comparison, paired confidence intervals, sensitivity analysis, and example Action Card tables |

### Follow the main experiment

1. **Build the cohort.** Start with 3,672 adults. Apply exam-quality and screening rules to obtain 3,375 for the primary analysis. [Cohort selection](docs/plots/cohort-selection.png)
2. **Compare predictions.** Select models on 2,700 training records and evaluate on 675 held-out adults. Training cross-validation selected CatBoost. Its test ROC-AUC was 0.820, compared with 0.798 for the Fatty Liver Index. [Comparison with 95% intervals](docs/plots/model-comparison.png) · [Evaluation curves](docs/plots/model-evaluation.png)
3. **Explain each outcome.** Start with the confusion matrix, then read one true negative, false negative, true positive, and false positive. Each example shows the measured CAP, predicted probability, and measurements that pushed the score up or down. [Confusion matrix](docs/plots/confusion-matrix.png) · [Individual explanations](docs/plots/individual-explanations.png)
4. **Test counterfactuals.** DiCE varies BMI and waist circumference and recalculates the derived biomarkers. In 31 of 32 sampled high-score cases, a simulated change crossed the model threshold and passed the experimental rubric. The Action Cards show examples.

## Run locally

**Example from a quick run.** One held-out adult had a measured CAP of 268 dB/m, above the study cutoff of 248. CatBoost gave a 25.5% probability, below the 50% decision threshold. The SHAP explanation starts at 59.1%. Waist circumference contributed −14.4 percentage points and triglycerides −14.1. Across all inputs the total change was −33.6 points, explaining this false negative.

From the project root, use a Python 3.12 virtual environment and run:

```sh
python -m pip install -r requirements-metalens.txt
python scripts/fetch_nhanes.py
```

Open either notebook in Jupyter or VS Code, select the project kernel, and choose **Run All**. The main experiment runs on CPU and supports a shorter run with `METALENS_MODE=quick`. To extract the saved notebook figures as PNGs, run `python scripts/export_plots.py`.

[Public CDC NHANES source files](https://wwwn.cdc.gov/nchs/nhanes/search/DataPage.aspx?Cycle=2017-2020)
