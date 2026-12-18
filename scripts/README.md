# Script catalogue

Run commands from the project root. Reusable calculations belong in `src/p053/`; these scripts orchestrate data preparation and separately identified studies.

## Project utilities

| Command | Purpose |
|---|---|
| `python scripts/prepare_local_data.py --help` | Import authorized input archives; use `--dry-run` before importing |
| `python scripts/make_source_bundle.py --help` | Export source code and documentation; not a dashboard data package |
| `python app/build_dashboard_data.py` | Build the presentation snapshot from existing research outputs |

## Original add-ons executed with A–K

`run_all.py` runs these after A–K when no `--only` is supplied. They retain their original exploratory status:

```sh
python scripts/research/skewt_repair/D_skewt_fixes.py
python scripts/research/skewt_repair/D_skewt_fixes_oos.py
```

Keep their historical `D_*` entry names and saved `C_*`/repair output names for traceability. They are not duplicate copies of the A–K notebooks.

## Later studies: run separately

These are not automatically rerun by `validate_all.py`.

| Entry | Prerequisites | Output location |
|---|---|---|
| `scripts/research/review_followups.py` | A–I outputs, prepared dashboard ledger, authorized portfolio inputs | `results/mt_followups/` |
| `scripts/research/alarm_strategy.py` | A–H outputs and monthly alarm/hedge inputs; optional `--plan B` | The output paths printed by the script, under `results/` |
| `scripts/research/turnover_control.py` | A's stock-level holdings and strategy inputs; `--check` additionally uses course optimizer data and OSQP | `results/turnover/` |
| `scripts/research/news/news_pull_ravenpack.py` | Authorized WRDS/RavenPack access and `wrds`; downloads data | `data/ravenpack/` |
| `scripts/research/news/news_crash_signals.py` | Prepared RavenPack data, A/B outputs and strategy histories | `results/news/` |
| `scripts/research/macro/macro_pull_fred.py` | Internet access; uses pandas and Python’s standard HTTP library | `data/macro/` |
| `scripts/research/new_signals/crash_signals_crsp_macro.py` | CRSP, A/B outputs and prepared FRED data | `results/new_signals/` |

`alarm_reporting.py` is a helper imported by `alarm_strategy.py`, not an independent analysis command.

For example, once authorized prerequisites are ready:

```sh
python scripts/research/review_followups.py
python scripts/research/alarm_strategy.py
python scripts/research/turnover_control.py
python scripts/research/news/news_crash_signals.py
python scripts/research/new_signals/crash_signals_crsp_macro.py
python app/build_dashboard_data.py
```

Download scripts are deliberately excluded from this example: run them only when you intend to fetch data with the required access. Optional tools such as `wrds` and `osqp` are not all part of the original research pins; install only those required by the selected study. See each script's module docstring for assumptions and command options.

The optional value–momentum study is implemented in `src/p053/value_momentum.py` and notebook I, rather than as another script. Its unit tests are `python tests/test_value_momentum.py`; the optional historical test requires additional data.
