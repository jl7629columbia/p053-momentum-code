# app/

`build_dashboard_data.py` collects the outputs of notebooks A–K into `app/data/` (the internal result bundle read by
`reports/final_report/gen_tables.py` and `gen_figs.py`). It needs step 2 of the reproduction (authorized data) first.

`app/data/` stays local and is not committed: it includes the daily cost ledger, which is derived from licensed CRSP data.
The public summary site and its summary-only data (monthly returns, result tables) are in
[p053-momentum-dashboard](https://github.com/jl7629columbia/p053-momentum-dashboard).
