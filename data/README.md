# Local research inputs

Authorized inputs stay here and are excluded from Git. See [reproduction instructions](../docs/reproduction.md) for archive import and environment overrides.

- `USstock_daily_20050101_20260331.parquet`: CRSP stock data.
- `F-F_Research_Data_Factors_daily.csv`: daily Fama–French factors.
- `author_package/`: the authors' replication package.
- `baseline/`: frozen reference result tables.
- `aqr_hml_devil_daily.xlsx`: AQR HML Devil daily factors (worksheet `HML Devil`); required by notebook I for the 15-strategy comparison since December 6. See [SELECTION15](../docs/SELECTION15.md).
- `macro/`, `ravenpack/`: later studies' local inputs.

Other supplied MAT/workbook files retain their names for compatibility. Do not rename or delete a supplied input merely because a similarly named file exists inside the author package. The dashboard's derived bundle is a separate directory, `app/data/`.

One legacy input remains in `results/H_turnover_monthly.csv`; it is immutable supplied data, not regenerated output. See `provenance/H_original_input.json`.
