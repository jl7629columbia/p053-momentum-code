# p053 · Portfolio Hedging and Timing for Momentum Strategies

**Columbia University · IEOR E4511 · Fall 2026 · Sponsor: Occudo**
Team: Jingyi Liao, Haixin Shen, Kathryn Lee, Michael Wang, Zhicheng Hu, Xuanyu Wang, Ruocheng Gu

This repository is the **complete source code** of project p053. It contains **code and documentation only**.
The research inputs (CRSP and RavenPack through WRDS, Bloomberg) are licensed and are **not included**; see [Data](#data).

| Deliverable | Where |
|---|---|
| Final report (PDF) | [`reports/p053_final_report.pdf`](reports/p053_final_report.pdf) |
| Source code | this repository |
| Interactive dashboard (summary results only) | <https://p053-momentum.streamlit.app> · code: [p053-momentum-dashboard](https://github.com/jl7629columbia/p053-momentum-dashboard) |

---

## For course staff: where to look

1. **What we found:** read the final report, [`reports/p053_final_report.pdf`](reports/p053_final_report.pdf).
2. **How it was computed:** each part of the analysis is one notebook in [`notebooks/`](notebooks/) (table below). The notebooks call the library in [`src/p053/`](src/p053/).
3. **How it is checked:** [`validate_all.py`](validate_all.py) runs 12 checks (unit tests in [`tests/`](tests/), ledger verification, a full rebuild). Status: [`docs/validation_status.md`](docs/validation_status.md).

Notebook outputs are cleared because they printed licensed data. Every table and figure in the report can be traced to its code with [`docs/project_map.md`](docs/project_map.md).

## Main result

Managed WML (Daniel–Moskowitz 2016 scaling, rebalanced monthly) is our recommended rule.

| 1935–2023, net of 10 bp costs and borrow | Managed WML | Static WML |
|---|---|---|
| Net Sharpe ratio | **1.09** | 0.64 |
| Difference (95% block-bootstrap interval) | **+0.45 (0.22 to 0.69)** | |
| Mar 9 – Sep 30, 2009 rebound | **+9%** | −83% |
| Approximate capacity | $32–159M | |
| Lead over static WML within Mar 2006–Mar 2026 alone | +0.37 (−0.08 to 0.80), not significant | |
| With exposure capped at 1× (1935–2023) | 1.03 | |

## Workstreams → code

| | Workstream | Notebook | Main modules | Owner |
|---|---|---|---|---|
| A | Momentum portfolios from CRSP | `01_build_momentum` | `momentum_figures.py`, `portfolio_accounting.py` | Haixin Shen |
| B2 | Real-time benchmark rules | `02_strategies` | `strategy_core.py` | Haixin Shen |
| C | Skew-t crash risk | `03_skewt` | `skewt_core.py` | Kathryn Lee |
| D | Costs, hedging, capacity | `04_costs_hedging_capacity` | `portfolio_accounting.py` | Michael Wang |
| E | Crash mechanism, hedge significance | `05_crash_hedge_significance` | `strategy_core.py` | Zhicheng Hu |
| F | Crowding and reversal | `06_crowding_reversal` | `crash_forecast.py` | Zhicheng Hu |
| G | Borrow and robustness | `07_borrow_robustness` | `portfolio_accounting.py` | Michael Wang |
| H | Crash models, winner-only rules | `08_crash_model_winners` | `crash_forecast.py`, `alarm_books.py` | Zhicheng Hu |
| I | Final framework, 15-candidate selection | `09_final_framework` | `final_comparison.py`, `value_momentum.py` | Xuanyu Wang |
| J | Timing decay and market states | `10_timing_decay_states` | `timing_regimes.py` | Ruocheng Gu |
| K | Execution and capacity | `11_execution_capacity` | `execution_analysis.py` | Ruocheng Gu |
| — | Integration, later studies, report | `run_all.py`, `validate_all.py`, `scripts/research/`, `reports/final_report/` | | Jingyi Liao |

Later studies (news sentiment, macro and large-cap signals, turnover control, execution lag, quintiles, look-back windows) are in [`scripts/research/`](scripts/research/); see [`scripts/README.md`](scripts/README.md). The analyses added in the report's review rounds (unified crash definitions, bootstrap intervals, cost schedules, leg-rebalancing bound, recent-window intervals, Kenneth French benchmark, 1× exposure cap) are in [`reports/final_report/extra/`](reports/final_report/extra/).

## Repository layout

```
src/p053/            library: portfolios, strategy rules, cost ledger, statistics
notebooks/01–11      one notebook per workstream A–K (outputs cleared)
scripts/             data import utilities and later research studies
tests/               unit and accounting tests
configs/config.yaml  every assumption: costs, borrow, lags, sample periods
reports/             final report PDF; LaTeX source and table/figure scripts
docs/                project map, reproduction guide, validation status, notes
data/README.md       list of required inputs (no data files)
run_all.py           rebuild all results
validate_all.py      run the 12 validation checks
```

## Data

No data files are in this repository. The required inputs and how to obtain them are listed in [`data/README.md`](data/README.md):

| Input | Source | Shareable |
|---|---|---|
| CRSP daily stock file, 2005–Mar 2026 (earlier history comes from the authors' package) | WRDS (CRSP) | No, licensed |
| RavenPack news analytics | WRDS (RavenPack) | No, licensed |
| Macro series used in later studies | Bloomberg / WRDS | No, licensed |
| Daniel–Moskowitz replication package | Authors' website | Download from source |
| Fama–French factors | Kenneth French Data Library | Public |
| HML Devil daily factor | AQR data library | Public |

Summary results that can be shared (monthly strategy returns and result tables) are in the dashboard repository under `app/data/`.

## Reproduce (requires authorized data)

```sh
python -m pip install -r requirements.txt     # Python 3.12
# place the inputs in data/ as listed in data/README.md
python run_all.py                              # rebuild every result in results/
python validate_all.py                         # 12 validation checks
```

Details: [`docs/reproduction.md`](docs/reproduction.md).

## Reference

Daniel, K. and Moskowitz, T. J. (2016), "Momentum Crashes," *Journal of Financial Economics* 122(2), 221–247.
