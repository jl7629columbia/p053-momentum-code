# p053 · Portfolio Hedging and Timing for Momentum Strategies — source code

Columbia University, IEOR E4511, Fall 2026. Sponsor: Occudo.
Team: Jingyi Liao, Haixin Shen, Kathryn Lee, Michael Wang, Zhicheng Hu, Xuanyu Wang, Ruocheng Gu.

This repository holds the **complete source code** of the project. It contains **no data**: the inputs are licensed
(CRSP and RavenPack through WRDS, Bloomberg) and cannot be shared. `data/README.md` lists every input and how to obtain it.

- Final report: [`reports/p053_final_report.pdf`](reports/p053_final_report.pdf) (LaTeX source and table/figure scripts in `reports/final_report/`)
- Public dashboard (summary results only): <https://p053-momentum.streamlit.app> · code: <https://github.com/jl7629columbia/p053-momentum-dashboard>

**Main result.** Managed WML (Daniel–Moskowitz 2016 scaling, rebalanced monthly) earns a net Sharpe ratio of 1.09 against 0.64 for
static momentum over 1935–2023 at 10 bp per dollar traded (difference +0.45, 95% block-bootstrap interval 0.22 to 0.69).

## Where things are

| Path | Contents |
|---|---|
| `src/p053/` | Library: portfolio construction, strategy rules, cost ledger, statistics, value–momentum, final comparison |
| `notebooks/01–11` | One notebook per workstream (A–K), outputs cleared: 01 build momentum (A), 02 strategies (B2), 03 skew-t (C), 04 costs/hedging (D), 05 crash mechanism (E), 06 crowding (F), 07 borrow/robustness (G), 08 crash models (H), 09 final framework (I), 10 timing decay (J), 11 execution/capacity (K) |
| `scripts/` | Later studies (news, macro, large caps, turnover control, execution lag, quintiles, look-back windows); see `scripts/README.md` |
| `reports/final_report/` | Report source: `main.tex`, `gen_tables.py`, `gen_figs.py`, and `extra/analysis*.py` for the review-round analyses |
| `tests/` | Unit and accounting tests |
| `configs/config.yaml` | All assumptions (costs, borrow, lags, samples) |
| `run_all.py`, `validate_all.py` | Rebuild every result; run the 12 validation checks |
| `docs/` | Project map, reproduction guide, validation status, research notes, history |
| `data/README.md` | Required licensed inputs and how to download them (no data files) |

## Reproduce (requires authorized data)

```sh
python -m pip install -r requirements.txt      # Python 3.12
# place the WRDS/AQR inputs as described in data/README.md, then
python run_all.py                               # rebuild results
python validate_all.py                          # 12 validation checks
```

See `docs/reproduction.md` for details and `docs/project_map.md` to trace each figure and table to its code.
