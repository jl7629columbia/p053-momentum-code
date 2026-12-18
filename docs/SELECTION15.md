# Final comparison: 15 strategies

The December 6 expansion adds **Dynamic half WML + half HML Devil** to Notebook I's formal candidate family. It was previously an optional diagnostic row. The original selection algorithm is unchanged, and the complete 15-column family is jointly resampled; the old adjusted p-values are not reused. This is a retrospective expansion after viewing the value results, not a preregistered test or a new holdout.

## What the rule selects

All candidates use the same 23,126 daily observations, January 2, 1935–December 29, 2023. The criterion is daily net Sharpe, annualized by sqrt(252), after 10 bp per dollar traded and borrow fees. A candidate must improve on constant 1x WML with a 21-day adjusted p-value below 0.05 and no deeper drawdown. Among qualifying candidates whose Sharpe difference from the highest-Sharpe candidate has two-sided p > 0.10, the rule chooses the lowest turnover. Failure to reject a difference does not prove equivalence.

| Strategy | Net Sharpe | Annualized net arithmetic return | Volatility | Maximum drawdown | Annual turnover |
|---|---:|---:|---:|---:|---:|
| Constant 1x WML | 0.6348 | 15.14% | 23.85% | 84.10% | 17.45x |
| Daily DM2016 | 1.0880 | 17.90% | 16.45% | 40.15% | 24.80x |
| Monthly DM2016 | 1.0878 | 18.80% | 17.29% | 54.55% | 21.15x |
| Dynamic half WML + half HML Devil | 0.9835 | 8.47% | 8.61% | 23.75% | 11.00x |

**Daily DM has the highest net Sharpe. The rule selects the value/momentum combination through its turnover tie-break.** The added candidate's adjusted p-values against WML are 0.0285, 0.0320 and 0.0455 for 21-, 63- and 252-day circular blocks, respectively, with 2,000 draws and seed 0. Its unadjusted p-value against the highest-Sharpe candidate is 0.2860. The longest-block result is close to the 5% threshold. Lower drawdown also reflects the combination's lower volatility; the allocation is not risk-matched to DM.

The half-WML and M3+FF3 books remain diagnostic controls outside the formal family. Notebook J/K, the extra execution lag, news, macro and turnover-control studies retain their original DM/WML scope. They do not establish the execution feasibility of value holdings.

## Portfolio and cost assumptions

At a formation close, use q=1 for a normal month; an M3 alarm month uses that close's DM2016 weight estimated on three-factor-hedged WML. Hold q/2 in raw WML and q/2 in AQR USA HML Devil from the next trading session for the month. Both factor allocations reverse when q is negative. There is **no traded FF3 hedge** in this combination and no second volatility rescaling.

Stock resizing trades both sides of each long-short sleeve. WML internal re-sort turnover comes from the existing ledger; before March 2006 it uses the project's modern-average proxy. Value internal two-sided turnover is assumed at 0.44 monthly per unit exposure. Base borrow is 1.5% annually for short WML losers, 0.5% for short WML winners when q is negative, and 1.5% on the value short in either direction. These are cost proxies, not observed value stock trades or realized lending fees.

All adverse assumptions combine 20 bp stock trading, doubled borrow, 1.5x pre-2006 internal re-sort proxies, 1% annual financing above |q|=1, and the existing tradable-hedge stress for candidates that actually trade those hedges. Observed outer resizing is not inflated by the pre-2006 proxy stress. In March 2006–March 2026, the new combination's Sharpe is 0.5769 base and 0.3715 all adverse; monthly DM is 0.5976 and 0.4544. **The historical choice does not dominate modern cost stress.**

In the previously observed January 2024–March 2026 extension, the combination has Sharpe 0.8766 versus 0.7277 for monthly DM and 0.8274 for constant WML. Its drawdown is larger than monthly DM's. This observed extension is not a pristine holdout.

Full-portfolio value/momentum capacity is **unavailable** without value stock holdings and ADV. Do not substitute WML-only capacity. A forward paper-trading record and value holdings/lending information are needed before an implementation claim.

## Reproduce with authorized local data

Supply the existing author/FF/CRSP inputs, original H turnover input, completed upstream results, and `data/aqr_hml_devil_daily.xlsx` (or `P053_DATA_DIR`). Run H if `H_m3_monthly_extended.csv` is missing. The workbook's `HML Devil` worksheet supplies `DATE` and `USA` daily decimal returns.

```sh
python run_all.py --only H     # only if the extended M3 forecasts need rebuilding
python run_all.py --only I
python app/build_dashboard_data.py
python validate_all.py --skip-pipeline
python app/build_dashboard_data.py      # refresh the validation snapshot
python -m streamlit run app/dashboard.py --server.port 8503
```

`app/research_review.py` on port 8504 uses the same current selection in workstream 06. Other research panels also require the original derived news/macro/execution supplements; viewing a source-only clone does not generate those inputs.

The 112 old-baseline comparisons remain a separate audit. On the updated local inputs, 28 match and 84 differ. The baseline is not overwritten and those differences are not relabeled as matches. `--strict-legacy` explicitly requires an exact old reference match. Current validation instead checks the expanded family, selection arithmetic, cost replay and available original evidence. An optional old-14 result archive can be provided with `P053_PREVIOUS_RESULTS_DIR`; its absence does not fail a source-only checkout.

The original source is commit `c74e87e4324c967ed92968345a3df980d9d1fecd`. The local archived-14 presentation is optional, not a tracked dependency. Notebook outputs, raw data, results, environments, IDE files and credentials remain local. The compact reviewed numerical record is `provenance/selection15_summary.json`.
