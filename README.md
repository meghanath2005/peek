# peek | MetaLens experiments

Can routine metabolic measurements predict CAP-defined liver steatosis, and which measurements explain a positive or negative prediction?

## Quick setup on Windows

1. Download [MetaLens-Setup.zip](https://github.com/meghanath2005/peek/releases/download/v1.0.0-portable/MetaLens-Setup.zip) and extract it to a writable folder on a Windows 10 or 11 x64 PC.
2. Double-click **Start MetaLens.cmd**. Keep the console open while using the dashboard. If the browser does not open automatically, use the dashboard URL printed in the console.
3. For administrator access, open **Super Admin** from the sidebar. The first launch creates a local demo account with user ID `admin` and password `admin`.

The bundle includes Python, dependencies, the trained model, both executed notebooks, and the public NHANES inputs. It runs offline after extraction and requires no separate Python installation or GPU. The launcher serves the research demo on that PC's loopback address.

## Notebook workflow

Read the notebooks in this order. Each runs independently and includes its saved tables and figures.

| Order | Notebook | Workflow | Outputs |
| --- | --- | --- | --- |
| 01 | [Baseline](01_Baseline.ipynb) | Merge NHANES data → build the adult cohort → train three classifiers → evaluate on held-out adults | Model performance table and Random Forest feature-importance plot |
| 02 | [MetaLens experiments](02_MetaLens_Experiments.ipynb) | Refine the cohort → compare models → explain decisions → validate on later adults → audit misses → prepare clinician review | Model comparison, Action Cards, calibration plot, threshold trade-offs, review packet |

### Follow the main experiment

1. **Build the cohort.** Start with 3,672 adults. Apply exam-quality and screening rules to obtain 3,375 for the primary analysis. [Cohort selection](docs/plots/cohort-selection.png)
2. **Compare predictions.** Select models on 2,700 training records and evaluate on 675 held-out adults. Training cross-validation selected CatBoost. Its test ROC-AUC was 0.820, compared with 0.798 for the Fatty Liver Index. [Comparison with 95% intervals](docs/plots/model-comparison.png) · [Evaluation curves](docs/plots/model-evaluation.png)
3. **Explain each outcome.** Start with the confusion matrix, then read one true negative, false negative, true positive, and false positive. Each example shows the measured CAP, predicted probability, and measurements that pushed the score up or down. [Confusion matrix](docs/plots/confusion-matrix.png) · [Individual explanations](docs/plots/individual-explanations.png)
4. **Test counterfactuals.** DiCE varies BMI and waist circumference and recalculates the derived biomarkers. In 31 of 32 sampled high-score cases, a simulated change crossed the model threshold and passed the experimental rubric. The Action Cards show examples.
5. **Validate on a later cohort.** Apply the frozen model to the August 2021–August 2023 NHANES cycle. Compare predicted and observed positive fractions across the probability range. The later sample includes adults with complete exams and available predictors, with broader eligibility for alcohol use and hepatitis. All results are unweighted. [Calibration by cycle](docs/plots/temporal-calibration.png)
6. **Audit missed positives.** Explain all 72 missed positives in the original holdout. Waist circumference was the strongest downward contribution in 53. Compare the positives recovered and false alarms added at thresholds of 0.40 and 0.30 in both cohorts. [Threshold trade-offs](docs/plots/threshold-tradeoffs.png)
7. **Review the explanations.** The notebook creates a blinded 36-card packet for clinicians to rate explanation clarity and scenario realism. Human ratings are pending. [Reviewer instructions](clinician_review/README.md)

## Run locally

**Example from the saved run.** One held-out adult had a measured CAP of 293 dB/m, above the study cutoff of 248. CatBoost assigned a 27.5% probability, producing a false negative at the 50% threshold. Waist circumference lowered the score by 18.1 percentage points and triglycerides by 9.8. All inputs together lowered the score by 31.6 points from its 59.1% training reference.

From the project root, use a Python 3.12 virtual environment and run:

```sh
python -m pip install -r requirements-metalens.txt
python scripts/fetch_nhanes.py
```

Open either notebook in Jupyter or VS Code, select the project kernel, and choose **Run All**. The main experiment runs on CPU and supports a shorter run with `METALENS_MODE=quick`. To extract the saved notebook figures as PNGs, run `python scripts/export_plots.py`.

[Public CDC NHANES source files](https://wwwn.cdc.gov/nchs/nhanes/search/DataPage.aspx?Cycle=2017-2020)

### Run the clinician workspace

After running notebook 02 in full mode, start the FastAPI application from the project root.

```sh
python -m uvicorn dashboard:app --host 127.0.0.1 --port 8787 --no-proxy-headers
```

Open the [local workspace](http://127.0.0.1:8787/). **New assessment** starts with 18 empty fields. Enter demographics, body measurements and labs, or import one row in NHANES format. Calculate the score to display the calibrated probability, signed SHAP contributions, Fatty Liver Index and Hepatic Steatosis Index. The app uses the calibrated tree exported by notebook 02. Research results describe the model's CAP-defined outcome.

Use the simulation panel to change BMI and waist circumference or search for a threshold crossing. The live search evaluates a bounded grid of values. The case library also includes the original DiCE simulations where available. Print an Action Card from a scored assessment. Fresh entries stay in the current page and are processed by the local server.

**Account and dataset administration.** To enable sign-in, run `python accounts.py create-admin YOUR_USERNAME` and choose a password at the local prompt. Open **Account & admin** to manage users and versioned research CSVs. Activating a dataset marks the selected version in the registry. Model training and export run in the notebook.

**Super Admin.** Open the dedicated [local sign-in](http://127.0.0.1:8787/super-admin) to manage accounts and dataset versions. Create a Super Admin on a new installation with `python accounts.py create-super-admin YOUR_USERNAME`. The command prompts for a password. Super Admin access uses the loopback server, and account records live in the local database.
