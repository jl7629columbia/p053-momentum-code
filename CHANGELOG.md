# Change log

## 2026-12-07 — Notebook I rerun; dashboards updated to the 15-strategy selection

- Download the AQR HML Devil daily workbook to `data/aqr_hml_devil_daily.xlsx`, rerun notebook I, rebuild `app/data/` and run `validate_all.py --skip-pipeline`: all 12 steps pass. Selected: Dynamic half WML + half HML Devil, net Sharpe 0.984 (0.9835 on the December 6 data vintage).
- Legacy audit vs. November 16: 45/112 identical, 67 differ (56 from the one-day information lag, 11 adjusted p-values from the 15-candidate family). Documented in `docs/validation_status.md` and on both dashboards.
- Sponsor dashboard (`app/dashboard.py`): restore the presentation layout and update it to the 15-candidate selection, with managed WML as the comparison; value-sleeve capacity shown as unavailable; Xuanyu's full tables kept at `?view=detail`.
- Research review: add the selection update and audit summary under the page header.
- Combine both views in one app (`app/main.py`) with sidebar navigation: Final presentation and Occudo technical review, both on port 8503.
- Final presentation restructured into the seven speaking parts (summary, approach, selection, costs, implementation, two lessons) with presenter labels; adds the same-rule half-WML control, the post-2016 timing-gain test and the value-sleeve capacity gap; next steps reduced to three deliverables with completion criteria; backup material moved to the end. Technical review renamed to Occudo technical review.

## 2026-12-06 — value/momentum enters the final 15-strategy family

- Read the original `final/p053-v1129` source at `c74e87e4324c967ed92968345a3df980d9d1fecd` before integrating the locally validated expansion. Preserve A–H/J/K strategy source and unrelated branch updates.
- Promote Dynamic half WML + half HML Devil from an optional comparison to formal candidate 15; rerun joint 21/63/252-day bootstrap, all cost scenarios, attribution and suspended-short sensitivity. Keep the half-WML and M3+FF3 books as diagnostic controls.
- The unchanged turnover tie rule now selects the combination (net Sharpe 0.9835, turnover 11.00x, adjusted p21 0.0285). Daily DM remains the highest-Sharpe candidate; monthly DM retains stronger modern all-adverse performance. The expansion is retrospective.
- Update the sponsor dashboard, MT workstream 06, selection metadata, config and presentation guidance. Label value turnover/borrow as assumptions and full value capacity as unavailable. Keep J/K and follow-ups explicitly DM/WML-specific.
- Make old-14 archive checks optional in source-only checkouts; retain the 112 legacy metric differences as a separate audit and support `--strict-legacy`. Do not replace the old baseline or claim the new candidate has executable stock-level capacity.
- Include app sources in source exports and clear notebook outputs. Raw inputs, results, environments, private archived bundles and credentials stay local. Detailed results and reproduction instructions are in `docs/SELECTION15.md`.

## 2026-12-06 — Notebook path correction after full-run feedback

- Fixed K's execution-protocol read after its move from `docs/` to `provenance/`; the first full rerun had completed A–J before stopping on this stale notebook-cell reference.
- Corrected J's local presentation-guide link. Research equations and protocol contents are unchanged.
- Added `tests/test_project_paths.py` to the validator before its expensive pipeline step, so the actual K protocol read and notebook guide links are checked early.
- Recovery runs K and the two original Skew-t add-ons, then validates the already completed pipeline outputs; it is recorded as reuse of existing outputs, not as another complete A–K run.

## 2026-12-06 — Navigation and source-layout cleanup

- Renamed the final linked worktree to `project_final pre/` and the earlier checkout to `archive_previous_version/`; Git worktree move/repair updated the shared-metadata association.
- Kept notebook 01–11 names, research equations, raw inputs, output filenames and saved result artifacts unchanged.
- Grouped later scripts under `scripts/research/`; renamed the technical review and bundle-builder entry points descriptively.
- Replaced the landing README with task-based getting-started instructions; separated reproduction, research notes and historical records.
- Updated runtime imports, relocated-script root discovery, the source exporter and Git allow rules for the new layout.
- See `docs/structure_changes.md` for the complete migration map and verification scope.

## 2026-12-03 - one-day information lag in notebook A (method change)

- Sponsor review: a signal computed from a close cannot be traded at that same close. Notebook A previously took
  each month's value weights (market cap), eligibility and decile breakpoints from the close of T, the last trading
  day of month t-1, and credited the new portfolio with the return from that same close. It now computes the target
  portfolio after the close of T-1 and buys it at the close of T, so no return between the signal and the fill is
  credited to the new portfolio. Day T is used only to check that a security can be bought (active, priced, not
  delisting). The 12-2 signal itself is unchanged; it already ended at the end of month t-2.
- `src/p053/portfolio_accounting.py`: new parameter `INFO_LAG_DAYS = 1` and `form_targets(..., info_lag=...)`.
  `info_lag=0` reproduces the previous code exactly (identical targets, formation table and counts on synthetic data).
  `K = 1` with a lag is rejected, because the formation month's return, including day T, would enter the signal.
- Notebook A: parameter `INFO_LAG` (the main run keeps the `12_2` tag; other values add `_lagN`); new section 4.1
  compares with the same-close outputs `A_{wml_daily,wml_monthly,formation_holdings}_12_2_lag0.csv` (copies of the
  2026-12-01 run made before this change); the IC cache is rebuilt when it is older than the ledger.
- `tests/test_portfolio_accounting.py`: lagged weights equal the caps of T-1, changing day-T caps or returns cannot
  change the portfolio, and a security that cannot be bought on day T is dropped.
- Notebook A rerun 2026-12-04 (section 4.1, same-close in brackets): monthly WML 13.05% a year (13.33%), Sharpe
  0.383 (0.395), t 1.72 (1.77), correlation 0.999; 99.9% of D1/D10 members unchanged; largest monthly change
  -3.6 points (2009-03). Reconciliation and IC rebuild errors stay below 1e-14.
- B-K not yet rerun: they still show same-close results. After rerunning them, the 112 frozen comparisons in
  `validate_all.py` are expected to differ from 11.16. H still reads the original 11.16 turnover input. K's execution
  study still describes a month-end decision executed from the next session; whether it should now start from day T
  needs checking against this change.

## 2026-11-29 - repository restructure (no method changes)

- Moved reusable modules from `code/` into the importable package `src/p053/`; added `src/p053/paths.py` as the single
  source of project folders (with `P053_*_DIR` environment overrides) and `pyproject.toml`.
- Moved notebooks to `notebooks/` with two-digit names (01-11), tests to `tests/`, and the data-import, bundling and
  exploratory skew-t scripts to `scripts/`.
- Generated outputs move from `code/output/` and `result/` to `results/` (`results/reports/`, `results/validation/`);
  local inputs `author_package/` and `baseline/` move under `data/`.
- Added `configs/config.yaml` (reference record of the frozen design) and `reports/`.
- Normalized committed line endings to LF, as `.gitattributes` already declared.
- Only imports and paths changed; strategy code, parameters and the selection rule are unchanged.

## 2026-11-28 — Presentation handoff

- Added a five-slide speaking guide with separate benchmarks for I and J and an execution-cost illustration from K.
- Corrected J's input description and shortened its static interpretation. The integrated default reads the B2/C pair from code/output. Rebound months are classified retrospectively, and the split-year exercise cannot identify a publication effect.
- Removed quoted single-security prices and returns reintroduced in Notebook I. The scenario calculation is preserved.
- Reviewed against momentum_v1127 after PR #2 (9ccf4e3). Checked I's saved headline rows, recomputed J's period and state comparisons, and regenerated K from local base inputs. This handoff does not claim a new full A–K run.

## 2026-11-27 - CX - original H input only

- Created a separate version, `momentum_v1127_CX_originalH`, preserving the previous integrated folder and all previous source archives.
- At the user's request, restored `code/output/H_turnover_monthly.csv` byte-for-byte from `momentum_priority1_fixed_20261116.zip` (1,213,646 stock-months).
- Removed the H generation call and the `turnover_cache.py` helper. H now directly reads the supplied CSV. Both full-pipeline entry points report a missing original input before starting a long run; they never generate it.
- The data-import script copies the supplied original CSV. Updated English and Chinese instructions to state this input requirement.
- Main strategies, selection, exploratory K assumptions and all other numerical methods are unchanged. Fresh local PyCharm execution and numerical comparisons passed as recorded below.

### Completed validation for original-H version

- PASS: fresh local PyCharm `Integrated validation` run with this project's Python 3.12.14, no skip flag, observed exit code 0. A-K, both standalone scripts, eight test/verification entry points and 112 frozen-main comparisons completed.
- PASS: H CSV SHA-256 `e7329f1264a4b267cb554efca7c92ea4878a13907f92b59fa4a67cae40c5b7da` and byte count 42,646,921 match the original ZIP and the run-start record. The file was unchanged throughout the run. Missing-input probes stopped with explicit errors and created no CSV.
- H summary maximum absolute change: 1.44e-15 versus the previous integrated version; 1.21e-13 versus 11.16. These are floating-point differences below 1e-8 after restoring the original table.
- All 112 main net-Sharpe, adjusted-p and capacity values are unchanged within 1e-8: maximum difference 1.19e-12 versus 11.16 and 0 versus the previous integrated version.
- Compared K capacity/cost tables: maximum change 0. The two added analyses remain exploratory and the main selection remains frozen.
- Checked H's direct read, missing-file behavior, original-file identity, all H summary sheets, main metrics, K tables and unchanged main-source files. No additional method defect was found in this scoped change. The requested behavior changes remove automatic H creation and report a missing original input before a long full run.
- Updated both READMEs, the results document, provenance and the separate GitHub source package. The source importer restores the original H input explicitly; local data and the interpreter are excluded from the upload.

## Earlier version history (H generation was subsequently removed above)


## 2026-11-26 - CX - integrated version

### Integration and frozen scope

- Created `momentum_v1126_CX_integrated`; no supplied archive or earlier working version was overwritten.
- Combined main's factor diagnostics and figure tests; BC-update's B significance tests and C repair diagnostics; ruocheng's J, timing module and tests; and the validated CX portability/cache repairs.
- Preserved the main strategy, 14-candidate selection family, main cost convention and bootstrap rule in I. New K studies and repair variants remain exploratory.
- Active code, comments and research reports are in English. A separate Chinese handover README was added at the user's request. Local historical evidence is retained unchanged under provenance and excluded from the source upload.

### Verified inherited problems and repairs

1. Previous-version fallback, subsequently removed at the user's request: H stopped when its supplied `H_turnover_monthly.csv` was absent. Added a raw-data rebuild helper and tested rebuilding in that earlier version. The current version restores the original input and uses direct reading only.
2. Both standalone repair scripts used another contributor's absolute input path. Replaced them with the portable corrected versions and project-relative current B/C inputs.
3. J used a separate, older B/C pair. It now reads the current integrated outputs; its real-data test no longer silently skips because that separate directory is missing.
4. `run_all.py` covered only A-I. Added J and K, both standalone exploratory entry points, and automatic report-directory creation.
5. The standalone design script's decade-volatility diagnostic could include the already observed recent extension. With SHOW_OOS false, all design diagnostics now use inputs cut at 2023-12-31. Common design samples are also enforced for BC's repair comparison: DM2016 design-period gross Sharpe changes from the unaligned 1.44 to 1.50 on the shared 1938-2009 dates, while the focus remains 1.47. This is sample alignment, not a strategy change.
6. Fixed strategy-test working-directory assumptions so the tests can run from the project root in PyCharm. Kept true constant WML distinct from the vol-matched benchmark and inherited the initial-capital drawdown correction.

- Removed unused alternate-language chart labels; the active English labels and all figure calculations are unchanged.

### Requested exploratory additions

- Added K and `execution_analysis.py`: participation limits 5%, 10%, 20%; execution horizons 1, 3, 5 sessions; fund sizes USD 10M, 100M, 500M.
- Reproduce I's existing capacity convention before changing assumptions. Separately rebuild drifted, signed and netted stock orders from the full accounting ledger for cost scenarios.
- Freeze month-end decisions, execute from the next session, and use preceding-month ADV and volatility. Record assumptions before inspecting K results in `provenance/execution_protocol.json`.
- Keep flat 10 bp charges constant across identical order baskets. Test zero impact and hypothetical transient-impact coefficients 0.25/0.5/1. Report priced coverage, locked orders, completion limits, and an identical common feasible basket.
- Added two dedicated test files with hand calculations, missing-liquidity tails, cross-leg netting, future perturbation, conserved flat costs and real-data checks.

### Resolved preflight corrections

- An exact-equality assertion returned 199999.99999999997 for a hand result of 200000. Changed that assertion to an explicit floating-point comparison; the model and expected number were unchanged. Both new test entry points passed after this correction.
- Replaced expected zero-ADV division warnings with a masked division; these orders remain unavailable and capacity/cost assumptions were not changed.
- Preflight capacity reproduces the selected main strategy's 10% baseline: about USD 31.35M for one day and USD 156.74M for five days. Completed execution evidence and exact final numbers are recorded below.

### Completed PyCharm validation

- PASS: local PyCharm ran `validate_all.py` with the new project interpreter and no skip flag; the observed process exit code was zero.
- Resolved environment setup failure in the previous integrated version: the first offline environment copy omitted prefix-level Jupyter templates. Restored shared resources, regenerated the local kernel specification and passed a lab HTML export smoke check before that version's successful complete rerun. The historical failed attempt remains in the previous local folder, `momentum_v1126_CX_integrated/validation/resolved_attempts/missing_jupyter_resources/`.
- PASS: A-K, both standalone exploratory scripts, all eight test/verification entry points and full-ledger reconciliation. H rebuilt its missing cache from raw data.
- PASS: all 112 frozen-main comparisons; largest absolute change 1.19e-12, below 1e-8. No main candidate or selection-rule change.
- Capacity sensitivity, one/five days: 5% ADV = USD 15.674259M / 78.371295M; 10% = USD 31.348518M / 156.742590M; 20% = USD 62.697036M / 313.485181M.
- Full K results and limits are in `docs/history/validation_2026-11-29.md`, `K_summary.xlsx` and the executed K report. Temporary-impact cost changes are model scenarios, not evidence of a new net-Sharpe improvement.

## 2026-11-27 - CX - Chinese handover guide

- Added `README_ZH.md` at the user's explicit request, preserving the English README.
- Documented full-project versus source-only setup, both required archives, project-interpreter selection, complete versus skipped-pipeline validation, the immutable 11.16 benchmark copy and source-only export.
- Included the Chinese guide in the source exporter and Git allowlist. Exported a separate handover source package, preserving the previous source folder and ZIP. No research formulas, data inputs or selection rules changed.
