> Current December 6 update: the final family has 15 candidates and the turnover tie rule selects Dynamic half WML + half HML Devil. See [SELECTION15.md](SELECTION15.md) for current results, limits and actual validation scope. The older sections below preserve historical reference runs; they are not a claim that current results match all 112 old values.

# Validated integration results

Version: `momentum_v1127_CX_originalH`. Complete local PyCharm execution passed: A-K, both standalone exploratory scripts, eight test/verification entry points and all 112 frozen-main comparisons. Observed exit code: 0. Detailed evidence remains local in `results/validation/` and `INTEGRATION_REPORT.html`.

## Original H input

H reads the original 11.16 CSV directly. It contains 1,213,646 rows and 42,646,921 bytes. Its SHA-256 is `e7329f1264a4b267cb554efca7c92ea4878a13907f92b59fa4a67cae40c5b7da`, unchanged before/after the full run and identical to the supplied archive. The automatic-generation helper is removed. Missing-input probes passed by stopping with an explicit error and creating no replacement.

Maximum absolute H summary differences: 1.44e-15 versus the previous integrated version and 1.21e-13 versus 11.16. All compared values are within 1e-8.

## Frozen main

The selected strategy remains monthly-updated DM2016. All 112 net-Sharpe, adjusted-p and capacity comparisons with 11.16 are within 1e-8; maximum difference 1.19e-12. Maximum change versus the immediately previous integrated version: 0. No main method or selection rule changed.

## Exploratory capacity (USD millions)

| Participation | One day | Three days | Five days |
|---|---:|---:|---:|
| 5% | 15.674259 | 47.022777 | 78.371295 |
| 10% | 31.348518 | 94.045554 | 156.742590 |
| 20% | 62.697036 | 188.091108 | 313.485181 |

Fixed orders, exposure and ADV make this scaling mechanical. The 10% case reproduces I's convention.

## Exploratory execution costs

USD 100M AUM, 10% ADV limit, hypothetical temporary-impact coefficient 0.5, 2006-2026:

| Schedule | Flat bp/year of AUM | Temporary-impact bp/year | Total modeled bp/year | Whole-order completion % |
|---|---:|---:|---:|---:|
| 1 day(s) | 91.799 | 206.663 | 298.461 | 89.520 |
| 3 day(s) | 91.799 | 119.317 | 211.115 | 96.873 |
| 5 day(s) | 91.799 | 92.422 | 184.221 | 98.109 |

Maximum change in the compared K tables versus the previous version: 0. Costs cover priced, unlocked orders and do not establish realized fills or full-strategy net returns. Flat costs are unchanged by slicing; hypothetical transient-impact savings do not establish a higher net Sharpe. Timing PnL, alpha decay, permanent impact and borrow availability are not estimated. All K studies remain exploratory.
