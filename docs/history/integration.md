# Integration provenance and validation

Exact source commits are in `provenance/sources.json`. The local full project carries the original CRSP/author inputs and an unchanged supplemental submission for regression checks. The source-only upload does not carry these inputs.

H directly reads the original 11.16 `results/H_turnover_monthly.csv`. It does not calculate, create or replace this input. Its archive entry, byte count and SHA-256 are recorded in `provenance/H_original_input.json`. A missing file stops the full runner before notebook A; `scripts/prepare_local_data.py` only copies the original table from the supplied archive. All other notebook outputs are produced normally.

The authoritative current data pair is `results/B2_strategies_daily.csv` plus `C_skewt_daily.csv`. J and both standalone repair entry points use that pair. Original supplemental CSVs remain under `provenance/original_submission` and are used only to reproduce the submitted positions in a dedicated test.

Notebook I is the main conclusion. Its original net Sharpe, adjusted p values and capacity are compared across all 14 candidates (112 numbers) with a tolerance of 1e-8. BC's new unadjusted gross-return tests and K's execution scenarios do not enter this frozen hypothesis family.

The K protocol records scenario assumptions before output inspection. Temporary-impact coefficients are uncalibrated assumptions. Linear fees are conserved, and the zero-impact control rules out false cost savings from slicing. Completion and coverage are reported because a cost formula does not establish that an order can actually be filled.

Run `validate_all.py` for A-K, the standalone entry points, all dedicated tests, full-ledger verification and frozen-metric comparison. Run `scripts/make_source_bundle.py` after validation to export cleared source notebooks and the matching active source tree. Do not commit local notebooks with execution output.
