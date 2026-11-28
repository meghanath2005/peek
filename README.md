# peek

MetaLens is a research notebook that compares models for predicting CAP-based hepatic steatosis from routine NHANES measurements. It rebuilds the cohort, evaluates five classifiers and clinical score benchmarks, and illustrates model explanations with SHAP and DiCE.

## Notebooks and reports

| Item | Notebook | HTML |
| --- | --- | --- |
| Full CPU experiment | [MetaLens experiments](MetaLens_Experiments.ipynb) | [Saved report](docs/index.html) |
| Three-model baseline | [Baseline notebook](notebooks/Mini_Clg.ipynb) | [Saved baseline report](docs/baseline.html) |

The notebooks contain saved outputs. Download and open the HTML files in a browser to view the exported reports. The baseline rebuilds the original cohort and compares three classifiers. The main experiment adds cohort exclusions, calibrated predictions, clinical benchmarks, and explanations. Both notebooks run from fresh kernels.

## Results

The primary cohort contains 3,375 adults, including 675 held out for testing. CatBoost was selected by training cross-validation and achieved 0.820 ROC-AUC on the test set. Random Forest achieved the highest observed test ROC-AUC at 0.822. DiCE found a threshold-crossing example that passed the experimental rubric for 31 of 32 sampled cases. The counterfactuals simulate model behavior.

### Plots

[Cohort selection](docs/plots/cohort-selection.png) · [Model comparison with confidence intervals](docs/plots/model-comparison.png) · [Confusion matrix](docs/plots/confusion-matrix.png)

![ROC, precision–recall, calibration, and exploratory decision curves](docs/plots/model-evaluation.png)

![Global CatBoost feature contributions from Tree SHAP](docs/plots/shap-feature-importance.png)

[Original Random Forest feature-importance plot](docs/plots/baseline-feature-importance.png)

## Run locally

1. Create and activate a Python 3.12 virtual environment.
2. Run the following commands from the repository root.

   ```sh
   python -m pip install -r requirements-metalens.txt
   python scripts/fetch_nhanes.py
   ```

3. Open `MetaLens_Experiments.ipynb` in Jupyter or VS Code, select the project Python kernel, and run all cells. The default run uses the CPU. Set the `METALENS_MODE` environment variable to `quick` for a smaller experiment.

To rebuild the HTML and PNG files from the executed notebooks, install `nbconvert==7.17.2` and run `python scripts/export_reports.py`.

The downloader uses the public [CDC NHANES 2017–March 2020 files](https://wwwn.cdc.gov/nchs/nhanes/search/DataPage.aspx?Cycle=2017-2020). The repository includes source code, aggregate results, and illustrative model outputs.
