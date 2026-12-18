# Project map

## Three ways to use the project

1. **Read or present:** launch `app/dashboard.py` or `app/research_review.py`. Both read `app/data/`; they do not train strategies.
2. **Reproduce A–K:** provide authorized inputs and run `validate_all.py`. This executes the original pipeline and checks.
3. **Explore additions:** run the specific entry in [scripts/README.md](../scripts/README.md). These studies have their own prerequisites and outputs.

## Original pipeline and its outputs

All listed result paths are under `results/`. Notebooks run in numerical order; their letter identifiers explain the output prefixes.

| Stage | Notebook | Main results |
|---|---|---|
| A | `01_build_momentum.ipynb` | `A_wml_daily_12_2.csv`, stock-level holdings, accounting checks |
| B | `02_strategies.ipynb` | `B2_strategies_daily.csv`, `B2_summary.xlsx` |
| C | `03_skewt.ipynb` | `C_skewt_daily.csv`, `C_summary.xlsx` |
| D | `04_costs_hedging_capacity.ipynb` | `D_summary.xlsx`, turnover and liquidity inputs |
| E | `05_crash_hedge_significance.ipynb` | `E_summary.xlsx`, conditional betas and hedge diagnostics |
| F | `06_crowding_reversal.ipynb` | `F_summary.xlsx` |
| G | `07_borrow_robustness.ipynb` | `G_summary.xlsx` |
| H | `08_crash_model_winners.ipynb` | `H_summary.xlsx`, alarm and winner-only diagnostics |
| I | `09_final_framework.ipynb` | **`I_summary.xlsx`, `I_net_returns_daily.csv`**: original selection and net results |
| J | `10_timing_decay_states.ipynb` | `J_by_state.csv`, `J_gain_change.csv` and other `J_*` diagnostics |
| K | `11_execution_capacity.ipynb` | `K_summary.xlsx`, capacity and execution scenarios |

The original two standalone Skew-t scripts are under `scripts/research/skewt_repair/` and are included in the default A–K runner. Their exploratory status has not changed.

## Inputs, calculations and presentations

```text
Authorized data + author package + original reference inputs
    → src/p053/ calculations, orchestrated by notebooks/01–11
    → results/ tables, ledgers and reports
    → app/build_dashboard_data.py
    → app/data/ prepared presentation bundle
    → app/dashboard.py or app/research_review.py
```

The bundle builder also reads outputs from later research studies displayed in the current review page. Those outputs must already exist; rebuilding A–K alone does not produce all of them. See the [script catalogue](../scripts/README.md).

Folder meanings:

- `data/`: local authorized inputs. Author package and reference summary tables live in `data/author_package/` and `data/baseline/`.
- `results/`: generated research outputs. **Exception:** `H_turnover_monthly.csv` is a supplied, immutable original input. Do not delete the whole directory as disposable cache.
- `results/reports/`: generated HTML notebook reports.
- `results/validation/`: logs and status records produced by the validator.
- `app/data/`: a derived dashboard snapshot; it is separate from raw data and excluded from the source export.
- `reports/`: human-authored submission deliverables, with current availability stated in its README.
- `docs/history/` and `provenance/original_submission/`: historical evidence; not active code entry points.

## Portable paths

`src/p053/paths.py` derives the root from its own location. The original root's date-specific name is not required. Large inputs can be kept elsewhere through environment variables:

| Variable | Default |
|---|---|
| `P053_DATA_DIR` | `data/` |
| `P053_AUTHOR_DIR` | `data/author_package/` |
| `P053_BASELINE_DIR` | `data/baseline/` |
| `P053_RESULTS_DIR` | `results/` |

Set these before starting Python. Author and baseline defaults are independent of `P053_DATA_DIR`. The current dashboard builder follows the local `results/` and `app/data/` layout; research output overrides are not automatically a dashboard-build override.
