# Reproduction guide

## 1. Choose an environment

Use a Python 3.12 environment. Run commands from the project root, the directory containing `run_all.py`. Create your own environment rather than relying on another teammate's interpreter path.

macOS / Linux:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` records the research dependencies. The dashboards additionally use `app/requirements.txt`. If you need both in one environment, install both lists. In PyCharm or VS Code, select the environment you created and open this project directory, not an old parent folder or a file inside a ZIP.

## 2. Provide authorized inputs

The complete local project already contains data and intermediate files. A **source-only checkout or source export** does not. Required inputs include:

- CRSP stock data and Fama–French data in `data/`, or `P053_DATA_DIR`.
- The author package under `data/author_package/`, or `P053_AUTHOR_DIR`.
- Original reference summaries under `data/baseline/`, or `P053_BASELINE_DIR`.
- **The original** `results/H_turnover_monthly.csv` from the November 16 archive. H reads this file and must not recreate it. Its source and hash are in `provenance/H_original_input.json`.
- Caches and supplemental reference evidence imported by the preparation script.

If starting from the authorized archives:

```sh
python scripts/prepare_local_data.py --base "/path/to/momentum_priority1_fixed_20261116.zip" --supplement "/path/to/evaluation_and_fix_2024-26-20261127T020703Z-1-001.zip" --dry-run
```

Check the proposed inputs, then remove `--dry-run` to import. The importer refuses different existing files and does not replace source code. Do not publish the archives or raw data as part of the source repository.

**Value–momentum input (required since the December 6 15-strategy comparison):** place the AQR HML Devil daily workbook at `data/aqr_hml_devil_daily.xlsx` (or in `P053_DATA_DIR`). The reader expects worksheet `HML Devil`, fields `DATE` and `USA`, decimal returns. Notebook I stops with a clear error if it or `results/H_m3_monthly_extended.csv` is missing; run `python run_all.py --only H` first if needed. See [the 15-strategy results](SELECTION15.md). See [additional studies](research/additional_studies.md) and `src/p053/value_momentum.py`.

## 3. Execute

```sh
python validate_all.py
```

This runs A–K, the two original Skew-t scripts, required tests and frozen metric comparisons. The default updates saved notebook outputs and generated tables. Main outputs:

- `results/validation/validation_status.json`: actual run status and executed steps.
- `results/validation/*.log`: individual run/test logs.
- `results/validation/key_metric_comparison.csv`: original 112 comparisons.
- `results/reports/Notebook_A_corrected.html` through `Notebook_K_corrected.html`: rendered notebook reports.

Useful alternatives:

```sh
python validate_all.py --skip-pipeline
python run_all.py --only I
python run_all.py --only K
python run_all.py --only A --figures-only
python tests/test_value_momentum.py
```

`--skip-pipeline` is a check of existing outputs, not a full rerun. `--only` assumes the selected stage's upstream outputs are available. Later research scripts and the value–momentum unit tests are not all included in the original validator; see [scripts/README.md](../scripts/README.md). Run `python tests/test_value_momentum.py --history` only with its optional workbook and historical reference outputs available.

## 4. Refresh the dashboards separately

```sh
python app/build_dashboard_data.py
```

The builder reuses notebook I's input/accounting cells, verifies its replay against the daily result file and packages existing output tables. It does not rerun the later studies. The current presentation requires their prepared outputs too; see the [script catalogue](../scripts/README.md) and [app instructions](../app/README.md). A successful A–K validation does not imply that the dashboard bundle has been refreshed.

## 5. Export sources

```sh
python scripts/make_source_bundle.py --output "/path/outside/final-project/p053_sources"
```

The destination must be new and outside the project. The source export includes current application code, theme, research scripts, notebooks, documentation and provenance records. It excludes raw data, all `app/data/` artifacts, generated research results and local environments. Notebook outputs and attachments are cleared only in the export. The export is not a ready-to-view dashboard package without the prepared derived bundle.

## Research interpretation

The original 14-candidate selection, J's daily strategy/regime diagnostics, K's hypothetical execution costs and later exploratory studies answer different questions. Keep their samples, cost conventions and status explicit. The current documentation does not reclassify the observed 2024–2026 extension as an untouched holdout.
