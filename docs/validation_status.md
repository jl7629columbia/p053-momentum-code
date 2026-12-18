# Current validation status · December 7, 2026

## Summary

Notebook I was rerun on December 7 with the 15-candidate family (AQR HML Devil daily workbook downloaded from aqr.com; data through August 2026; the project sample still ends March 2026). The dashboard bundle was rebuilt and `python validate_all.py --skip-pipeline` was run.

- **All 12 validation steps pass** (path, accounting, strategy, figure, timing, capacity, execution-cost, full-ledger, exploratory, value–momentum and final-comparison tests, plus the metric comparison). Status: `PASS_USING_EXISTING_PIPELINE_OUTPUTS`.
- **Legacy audit against the November 16 summary: 45 of 112 metrics identical within 1e-8, 67 differ.** This audit is reported separately and does not overwrite the old baseline.
- Selected strategy: **Dynamic half WML + half HML Devil** (net Sharpe 0.984, 1935–2023); the DM2016 rule keeps the highest net Sharpe (daily 1.0886, monthly 1.0884). Xuanyu's December 6 run reported 0.9835 for the combination; the small gap reflects AQR's revisions to the HML Devil history between data vintages.
- The run used the analysis VM's Python 3.10 packages (pandas 2.3.3, numpy 2.2.6), not the pinned versions; `validation_status.json` records the differences.

## Legacy audit: what differs and why

| Comparison group | Identical | Compared | Largest difference | Source |
|---|---:|---:|---:|---|
| Net Sharpe, 1935–2023 (selection sample) | 14 | 14 | — | — |
| Adjusted selection p-values (21/63/252-day blocks) | 31 | 42 | 0.015 | 15th candidate enlarges the multiple-testing family |
| Net Sharpe, March 2006–March 2026 | 0 | 14 | 0.002 | One-day information lag (`INFO_LAG = 1`, December 3) |
| Net Sharpe, January 2024–March 2026 | 0 | 14 | 0.025 | One-day information lag |
| Capacity estimates ($ million) | 0 | 28 | 3.5 (about 1–2%) | One-day information lag |
| **Total** | **45** | **112** | | |

The 56 differences recorded on December 6 (14-candidate rerun) are the information-lag rows above. The 11 additional differences are adjusted p-values: the joint maximum-statistic adjustment now covers 15 strategies, which raises them slightly. Xuanyu's December 6 run reported 84 differences on his inputs; the three counts differ because the candidate family and input vintages differ. None of the differences changes the ranking of the original rules or the selection outcome.

`results/validation/key_metric_comparison.csv` contains every value and difference.

## Earlier record (December 6)

## Runtime repair

The first full rerun completed A–J, then K stopped because it still referenced `docs/execution_protocol.json`. K now reads the preserved protocol from `provenance/execution_protocol.json`. K and both original Skew-t add-ons subsequently completed. `tests/test_project_paths.py` now checks K's actual protocol read before a long validation run.

Pandas `FutureWarning` messages about Boolean `fillna` downcasting were non-fatal. The optional value–momentum comparison was skipped because `data/aqr_hml_devil_daily.xlsx` was not present; that extension was not recomputed.

## What passed and what did not

The recovery validation ran with `--skip-pipeline`, reusing the user's completed A–J and the repaired K outputs. Its nine path/accounting/strategy/exploratory verification steps passed, including full stock-ledger verification. The strict comparison against the November 16 summary did **not** pass:

| Stored comparison group | Matches within 1e-8 | Compared |
|---|---:|---:|
| Net Sharpe, 1935–2023 | 14 | 14 |
| Original adjusted selection p-values | 42 | 42 |
| Net Sharpe, 2006–March 2026 | 0 | 14 |
| Net Sharpe, 2024–March 2026 | 0 | 14 |
| Capacity estimates | 0 | 28 |
| **Total** | **56** | **112** |

`results/validation/key_metric_comparison.csv` contains every value and difference. `validation_status.json` correctly remains FAIL for this strict old-reference comparison; no tolerance was widened and no reference summary was replaced.

## Method and reference versions must be separated

The December 3 entry in `CHANGELOG.md` documents the earlier method change: notebook A uses information at T−1 and trades at the month-end close T (`INFO_LAG = 1`), whereas the original stored results used the same-close convention. That entry explicitly says B–K had not yet been rerun and that the 112 comparisons were expected to differ after rerunning them. The latest full recomputation exposes that previously documented version mismatch.

This cleanup/path repair did not change `INFO_LAG`, the strategy formulas or the original reference summary. Differences in the full recalculation should be reviewed under the changed method, including downstream cache and execution-timing assumptions, rather than suppressed as floating-point noise.

A separately identified lagged-method reference can be established after that review. It must not overwrite the original reference or be declared equivalent to the original method. The existing dashboard bundle is an older derived snapshot and is not automatically refreshed by validation; do not interpret it as the just-recomputed output until it is deliberately rebuilt and reviewed.
