# Structure cleanup · December 6, 2026

## One maintained local project

The current final-version directory is **`project_final pre/`**. The earlier checkout is **`archive_previous_version/`**. `_inputs/` is reference/import material. Only the final-version directory is an active project entry point.

The final directory was moved with `git worktree move`; after renaming the archived primary checkout, `git worktree repair` updated the final checkout's shared-metadata location. Keep `archive_previous_version/.git`, which stores the Git metadata used by both checkouts.

For an existing IDE project, reopen **`project_final pre/`** and update any externally saved working-directory or interpreter settings. Quote this path in shell commands because it contains a space. The parent directory's README points to this final version.

Naming history, for interpreting old records only: `momentum_v1127/` → `project/` → `project_final pre/`; the earlier folder `main/` → `archive_previous_version/`. Earlier validation logs and source fingerprints retain their original recorded locations; those are historical evidence, not runnable current paths.

## Entry-point changes

| Previous path (inside the old project root) | Current path |
|---|---|
| `app/mt_review.py` | `app/research_review.py` |
| `app/build_data.py` | `app/build_dashboard_data.py` |
| `scripts/mt_followups.py` | `scripts/research/review_followups.py` |
| `scripts/alarm_strategy.py` | `scripts/research/alarm_strategy.py` |
| `scripts/alarm_reporting.py` | `scripts/research/alarm_reporting.py` |
| `scripts/turnover_control.py` | `scripts/research/turnover_control.py` |
| `scripts/news/` | `scripts/research/news/` |
| `scripts/macro/` | `scripts/research/macro/` |
| `scripts/new_signals/` | `scripts/research/new_signals/` |
| `scripts/exploratory_skewt_repair/` | `scripts/research/skewt_repair/` |

The sponsor page remains `app/dashboard.py`; the primary commands remain `run_all.py` and `validate_all.py`. Internal path discovery, dynamic imports, the runner and exploratory tests were updated for the new script locations.

## Document changes

| Earlier location | Current location / purpose |
|---|---|
| Long root README with mixed setup/history/research | Short task-based `README.md`; details in `docs/` |
| `docs/INTEGRATION.md` | `docs/history/integration.md` |
| `docs/RESULTS.md` | `docs/history/validation_2026-11-29.md` |
| `docs/PRESENTATION.md` | Original preserved in history; current guide is `docs/presentation_guide.md` |
| `report/K_execution_theory.md` | `docs/research/execution_cost_model.md` |
| `report/new_research_after_mt_review.md` | `docs/research/additional_studies.md` |
| `docs/execution_protocol.json` | `provenance/execution_protocol.json` (same contents) |
| `report/` submission placeholder | `reports/`, with an explicit deliverable inventory |

All 11 notebooks, raw inputs, supplied evidence, stored output names and original result tables retain their contents. In particular, **H's original input remains at its legacy `results/H_turnover_monthly.csv` path**. Old absolute locations inside provenance and earlier logs remain historical evidence, not current path configuration.

## Source export and dependencies

The source exporter now includes both app entry points, shared CSS, theme configuration, recursive guides and relocated research scripts. It still excludes authorized/derived data and generated results. Notebook outputs are cleared only in exported copies. Local folder guides are included without exporting their data.

The dashboard's pandas version range was widened from `<3` to `<4` so it does not directly conflict with the original research file's pandas 3.0.3 pin. This is dependency-range consistency; it does not by itself establish validation on every supported pandas version.

## Verification scope

The cleanup is a path/documentation refactor, not a new historical result calculation. Verification covers Python syntax, relocated root paths, current documentation links, original notebook/result fingerprints, existing regression tests, both app entry points and the source export. Outcomes of the completed checks are recorded below. A full A–K numerical rerun is separate and is not claimed merely from restructuring files.


Completed checks:

- **37 Python modules:** syntax parsed successfully; relocated research entry points resolve the correct project root.
- **Nine regression/verification entry points:** portfolio accounting, momentum figures, timing regimes, capacity, execution costs, Skew-t portability, strategies, value–momentum unit tests and the full stock ledger all passed.
- **Both dashboard entry points:** rendered successfully through Streamlit AppTest from the renamed project.
- **Current documentation:** 41 local Markdown links checked, with no missing target.
- **Content preservation:** all 11 notebooks remain byte-identical to the pre-cleanup copy. The original H input, I summary, daily net returns and dashboard ledger retain their SHA-256 hashes.
- **Export:** the current source inventory includes both app views, shared style, theme, guides and relocated scripts; it excludes raw data, `app/data/`, generated results and macOS resource-fork files. Exported notebook outputs are cleared without changing originals.

The regression checks used the available local Python environment; this is not a fresh installation of every pinned dependency and not a new full A–K run. Tests and evidence for this cleanup were stored separately from the project's prior full-run validation record.


### Follow-up correction after the first full rerun

The user's subsequent A–K rerun completed A–J but exposed a missed notebook-cell reference: K still read `docs/execution_protocol.json` after the file moved to `provenance/`. That input reference is corrected. J's Markdown link to the presentation guide is also corrected. These two cell-source edits supersede the initial notebook byte-identity statement above; they change paths and documentation only, not research calculations.

`tests/test_project_paths.py` now evaluates K's actual protocol-reading expression and checks notebook-local guide links before the validator starts the expensive pipeline. Earlier Python-module syntax checks alone did not cover this notebook runtime dependency.
