# Data (not included)

This folder is empty in the public repository. The inputs below are needed to rebuild the results. Licensed data must be
downloaded by each user with their own access and must not be redistributed.

| File expected in `data/` | Contents | Source | Shareable |
|---|---|---|---|
| `USstock_daily_20050101_20260331.parquet` | CRSP daily stock returns, prices, shares, volume, delistings | WRDS · CRSP | No, licensed |
| `alldata_lb(12,2).mat`, `alldata_lb(12,2)_d.mat`, `replication_data.xlsx`, `author_package/` | Daniel–Moskowitz (2016) replication package (monthly and daily decile history to 2023) | Authors' website | Download from source |
| `F-F_Research_Data_Factors_daily.csv` | Fama–French daily factors | Kenneth French Data Library | Public |
| `aqr_hml_devil_daily.xlsx` (sheet `HML Devil`) | AQR HML Devil daily value factor | AQR data library | Public |
| `ravenpack/` | RavenPack news analytics, aggregated by market and momentum leg | WRDS · RavenPack (`scripts/research/news/news_pull_ravenpack.py`) | No, licensed |
| `macro/` | Rates, credit spreads, VIX and other macro series for later studies | Bloomberg / WRDS | No, licensed |
| `baseline/` | Frozen reference result tables used by the legacy audit | Earlier project version | No, derived from CRSP |

One further supplied input, `results/H_turnover_monthly.csv`, came from an earlier project version and cannot be regenerated;
see `provenance/H_original_input.json`.

`scripts/prepare_local_data.py` imports these inputs from archives (`--dry-run` first). See `docs/reproduction.md`.
