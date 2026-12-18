# IEOR 4511 Momentum Strategies: Integrated Local Version

## Repository layout (restructured 2026-11-29)

```
README.md, CHANGELOG.md
pyproject.toml        package metadata (pip install -e ".[dev]"); exact pins in requirements.txt
run_all.py            one command reruns notebooks A-K and the exploratory scripts
validate_all.py       full rerun + tests + 112 frozen-result comparisons
configs/config.yaml   reference record of the frozen design and parameters
src/p053/             importable package with all reusable logic
    paths.py            every folder the project reads or writes (overridable by environment variables)
    strategy_core.py    signals, real-time scaling, costs, hedges, bootstrap
    skewt_core.py       score-driven skewed-t filter
    portfolio_accounting.py, momentum_figures.py, timing_regimes.py, execution_analysis.py
notebooks/            01_build_momentum.ipynb ... 11_execution_capacity.ipynb (A-K, run in order)
tests/                test_*.py and verify_full_ledger.py
scripts/              prepare_local_data.py, make_source_bundle.py, exploratory_skewt_repair/
docs/                 presentation guide, integration notes, results, execution protocol
report/               final write-up and slides (to be added)
provenance/           source commits and input hashes
data/                 NOT committed: CRSP parquet, Fama-French files, data/author_package/, data/baseline/
results/              NOT committed, rebuilt by run_all.py: tables, caches, results/reports/, results/validation/
```

Large inputs can stay outside the repository: set `P053_DATA_DIR`, `P053_AUTHOR_DIR`, `P053_BASELINE_DIR` or
`P053_RESULTS_DIR` (see `src/p053/paths.py`).

| Reported result | Notebook | Main output in `results/` |
|---|---|---|
| Momentum portfolios, ledger checks | A `01_build_momentum` | `A_wml_daily_12_2.csv`, `A_holdings_daily_12_2.parquet` |
| Timing strategies (BS2015, cdVol, DM2016) | B `02_strategies` | `B2_strategies_daily.csv`, `B2_summary.xlsx` |
| Skew-t timing and repair | C `03_skewt` | `C_skewt_daily.csv`, `C_summary.xlsx` |
| Costs, decay, hedging, capacity | D `04_costs_hedging_capacity` | `D_summary.xlsx` |
| Crash anatomy, hedge + timing, significance | E `05_crash_hedge_significance` | `E_summary.xlsx` |
| Crowding and reversal | F `06_crowding_reversal` | `F_summary.xlsx` |
| Borrow and robustness | G `07_borrow_robustness` | `G_summary.xlsx` |
| Crash model, winner-only, turnover crowding | H `08_crash_model_winners` | `H_summary.xlsx` |
| **Final framework and headline table** | I `09_final_framework` | `I_summary.xlsx`, `I_net_returns_daily.csv` |
| Timing decay and market states | J `10_timing_decay_states` | `J_*` tables |
| Execution capacity and costs (exploratory) | K `11_execution_capacity` | `K_summary.xlsx` |

For the group presentation, use the [five-slide speaking guide](docs/PRESENTATION.md). Notebook I selects the monthly strategy, J studies daily timing across regimes, and K prices alternative execution schedules.

### Value and momentum on the 1935–2023 trading calendar

The additional comparison in Notebook I pairs raw WML with the US HML Devil value factor. Each month-end, both legs take half the same total position. A normal month uses 1. An M3 alarm month uses the DM2016 weight estimated on three-factor-hedged WML at the preceding close. The weight applies on the next trading day and stays fixed for the month. Negative weights reverse both legs. FF3 hedge P&L enters only the separate M3 + FF3 benchmark.

Download the daily workbook, save it locally as `data/aqr_hml_devil_daily.xlsx` (or under `P053_DATA_DIR`), and keep it out of Git. The reader uses worksheet `HML Devil`, columns `DATE` and `USA`, with returns in decimal units. Without this optional workbook, I prints the missing path and produces its original tables. [AQR daily data](https://www.aqr.com/Insights/Datasets/The-Devil-in-HMLs-Details-Factors-Daily)

The two portfolios have identical WML holdings and use Notebook I's stock and borrow costs. For value, the backtest charges 10 bp per dollar of stock traded. A position change trades both the long and short sides. At each formation close, internal stock trading adds 0.44 times the absolute new value position. This monthly two-sided proxy uses the historical US HML Devil turnover estimate in Table VI of Frazzini, Israel and Moskowitz. Borrow accrues at an assumed 1.5% per year on the absolute held value position in either direction, using 252 trading days. This extends the project's loser-leg base rate to value. Stock charges apply to end-of-day gross wealth, with no additional factor trading fee. [Trading Costs of Asset Pricing Anomalies](https://spinup-000d1a-wp-offload-media.s3.amazonaws.com/faculty/wp-content/uploads/sites/3/2019/09/TradingCostofAssetPricingAnomalies.pdf)

With the project's A–G inputs and outputs available, run from the repository root:

```shell
python run_all.py --only H
python run_all.py --only I
python tests/test_value_momentum.py --history
```

H saves `results/H_m3_monthly_extended.csv` with the probability, threshold and alarm for each holding month from January 1935. I writes the five-strategy comparison to sheet `value_momentum_1935_2023` and the underlying daily net returns to `value_momentum_daily` in `results/I_summary.xlsx`. The original selection bootstrap covers its 14 original candidates. The new comparison is exploratory.

On the reference data, the two strategies cover 23,126 common trading days. The dynamic half-WML control has net Sharpe 0.881, annualized net return 8.31%, maximum drawdown −25.15% and six months below −10%. Adding half HML Devil gives 0.984, 8.48%, −23.74% and one month. Annual returns use 252 times the daily arithmetic mean. Monthly losses compound daily net returns.

**Current H input policy:** use the original 11.16 `results/H_turnover_monthly.csv` without recalculation. The previous automatic-generation helper has been removed. Complete local PyCharm validation passed: A-K, both standalone scripts, eight test/verification entry points and 112 frozen-main comparisons. The H input's SHA-256 was unchanged by the run.

This version integrates the 11.16 data package, `main`, `BC-update`, the ruocheng timing-state branch, and the separately validated portability repairs. The frozen main strategy remains **DM2016 with monthly updating**. The two new execution studies are **exploratory** and do not enter Notebook I's selection family.

## Run in PyCharm

Open this **extracted project directory**, not an individual file inside a ZIP. Files under `__MACOSX/` with a `._` prefix are resource-fork metadata and are not notebooks.

1. Select the existing interpreter `.venv/Scripts/python.exe` in the project. The prepared local environment uses Python 3.12.14 and the exact `requirements.txt` pins. The interpreter belongs to this project; other projects can retain their own Python versions.
2. Run the shared local configuration **Integrated validation**. It runs `validate_all.py` from the project root, executing A-K, the two standalone exploratory scripts, the required tests, new tests, full-ledger verification, and comparison with 11.16.
3. Execution logs and the final status are in `results/validation/validation_status.json`. Regenerated notebook reports are in `results/reports/Notebook_A_corrected.html` through `Notebook_K_corrected.html`.

For a faster rerun of the two new studies, select **Execution scenarios only**, or run `run_all.py --only K` after the upstream outputs exist. The runner includes J as well as K; neither is omitted from the default full pipeline.

On a different Windows machine, create your own Python 3.12 environment and install the pins:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe validate_all.py
```

[PyCharm interpreter configuration](https://www.jetbrains.com/help/pycharm/configuring-python-interpreter.html) explains how to select an existing local environment. Jupyter is not required as an external server for the runner.

## Code and data layout

| Location | Contents |
|---|---|
| `run_all.py` | Execute A-K and both standalone exploratory entry points; export HTML. |
| `validate_all.py` | End-to-end execution, eight test/verification entry points, 112 frozen metric comparisons. |
| `notebooks/01_...ipynb` through `09_...ipynb` | Main accounting, strategies, skew-t, costs, crash analysis, robustness and frozen final framework. |
| `notebooks/10_timing_decay_states.ipynb` | J: timing-gain changes and attribution by market state, now using the corrected current B/C outputs. |
| `notebooks/11_execution_capacity.ipynb` | K: 5/10/20% ADV capacity and 1/3/5-day execution-cost scenarios (exploratory). |
| `src/p053/execution_analysis.py` | Reusable capacity, stock-order, liquidity and execution-cost calculations. |
| `tests/test_capacity_sensitivity.py` | Hand cases, missing-liquidity tails, original-I reproduction and capacity sensitivity. |
| `tests/test_execution_costs.py` | Cost arithmetic, netting, conserved flat charges, future perturbation and real-data feasibility. |
| `scripts/exploratory_skewt_repair/` | Portable exploratory design/recent scripts and regression checks. |
| `data/` (including `data/author_package/` and `data/baseline/`) | Local inputs from the authorized original ZIP; not part of the source upload. |
| `results/H_turnover_monthly.csv` | Required original 11.16 input; read directly and never generated by H. Its source and SHA-256 are in `provenance/H_original_input.json`. |
| Other `results/` files, `results/reports/`, `results/validation/` | Other supplied caches, generated tables, notebook reports and verification evidence. |
| `provenance/original_submission/` | Unchanged supplemental evidence for reproduction; not an active entry point or upload source. |
| `docs/execution_protocol.json` | Assumptions recorded before inspecting the new execution-study results. |

## The two added studies

**Capacity.** Reproduce I's 10% participation convention first, then vary participation to 5% and 20%, with 1, 3 and 5 execution days. Show the median and stressed 25th-percentile month. The target-turnover capacity proxy is kept separate from the ledger-based cost-order calculation. With fixed orders and ADV, capacity scales mechanically with the assumed participation and horizon.

**Execution costs.** A month-end decision is executed from the next session, either concentrated in one day or sliced equally across 3/5 days. Use drifted old ledger positions, new opening target weights and the same monthly DM exposure. Net orders by stock across both legs. The hybrid-history DM exposure is applied to A's self-built stock books as an implementation proxy, not a reconstruction of the authors' historical holdings. Use only the preceding month's ADV and daily volatility. Flat charges remain 10 bp per dollar traded; the additional hypothetical temporary-impact coefficient is varied over 0, 0.25, 0.5 and 1. Fund sizes are USD 10M, 100M and 500M.

The zero-impact case must show identical flat costs for identical quantities. Model-based temporary-impact savings do not establish a higher net Sharpe: timing PnL, alpha decay, permanent impact and borrow availability are not estimated. Coverage and whole-order completion under the participation limit accompany cost estimates; locked or unpriced orders are not silently counted as executed. `K_summary.xlsx` and the K CSVs contain all scenarios.

## Import inputs into a source-only checkout

The complete local directory already contains the input data. Local PyCharm run configurations are included only in the full directory; in a source-only checkout, run validate_all.py directly or create a corresponding IDE configuration. A new source-only checkout needs the authorized archives:

```powershell
python scripts/prepare_local_data.py --base "C:\path\momentum_priority1_fixed_20261116.zip" --supplement "C:\path\evaluation_and_fix_2024-26-20261127T020703Z-1-001.zip"
python validate_all.py
```

The importer checks paths and existing-file CRCs, excludes macOS metadata, and does not replace source code or different existing inputs. It also imports the original I summary for frozen-metric comparison. H reads the original `results/H_turnover_monthly.csv` directly. If it is missing, restore it from the 11.16 archive; no automatic generation is enabled. After changing input data, use a new version and review the corresponding caches; the new K liquidity cache validates its raw-source SHA-256. The required H input must still be supplied explicitly.

## Prepare the GitHub-style upload

```powershell
python scripts/make_source_bundle.py
```

This creates a separate source tree and ZIP beside the full project. The layout follows the existing repository: root entry points, dependency pins, `src/p053/` modules, `notebooks/`, `tests/`, `scripts/`, `configs/` and `report/`. English documentation, the change log and protocol/provenance metadata are also included. Notebook outputs and attachments are cleared. Data, author files, results, raw evidence, `.venv`, IDE files and caches remain local. Existing output destinations are never overwritten.

See `CHANGELOG.md` for inherited fixes, newly repaired problems, numerical changes and actual validation status. A successful execution does not re-establish the chronology of the original exploratory selection or turn the already observed recent extension into an untouched holdout.
