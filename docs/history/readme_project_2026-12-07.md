# IEOR4511 · Momentum crash risk and implementation

**Project p053 · Columbia University**

Local final-version directory: **`project_final pre/`**. The sibling `archive_previous_version/` is an archive, not the current project.

We study when a stock momentum portfolio should reduce exposure, and whether its historical benefits survive trading costs, stock borrowing and liquidity limits. The starting point is Daniel and Moskowitz (2016), *Momentum crashes*.

The project connects a CRSP portfolio reconstruction, real-time strategy comparisons, implementation scenarios and interactive presentations. **Current final comparison (December 6): 15 strategies.** Notebook I now formally includes **Dynamic half WML + half HML Devil**. Under the unchanged selection rule, **DM2016 has the highest net Sharpe, and the value/momentum combination is selected by the lower-turnover tie rule**. Expanding the family after viewing the value results is retrospective, not preregistered; monthly DM2016 (the previous 14-candidate choice) keeps stronger modern all-adverse cost performance. See [the 15-strategy results](docs/SELECTION15.md). Later alarm, news, macro and turnover studies remain **exploratory DM/WML additions** outside the selection family.

> **Current validation status (December 7):** notebook I rerun with the 15-candidate family; all 12 validation steps pass. The 112 comparisons with the November 16 reference are a **separate legacy audit**: 45 identical (including every 1935–2023 selection-sample Sharpe), 67 differ. 56 differences come from the one-day information lag (recent-period Sharpe and capacity) and 11 from the larger multiple-testing family (adjusted p-values); all are small and none changes the selection. The old baseline is not overwritten, and `--strict-legacy` requires an exact old match. See [current validation status](docs/validation_status.md) and [the 15-strategy results](docs/SELECTION15.md).

## Start here

Choose the task you need; you do not need to rerun the research to view an existing dashboard.

| I want to… | Start with… |
|---|---|
| Understand the project and its findings | The [presentation dashboard](app/README.md), then [presentation guide](docs/presentation_guide.md) |
| Review methods and the team's research workstreams | `app/research_review.py`; see [dashboard instructions](app/README.md) |
| Reproduce the original research | [Reproduction guide](docs/reproduction.md), then `python validate_all.py` |
| Inspect later experiments | [Research extensions](docs/research/README.md) and [script catalogue](scripts/README.md) |
| Find a result or understand a folder | [Project map](docs/project_map.md) |
| Understand what changed in this cleanup | [Migration notes](docs/structure_changes.md) |

## View the dashboards

Run these commands **from this directory** (the directory containing this README). Python 3.12 is the documented research environment.

```sh
python -m pip install -r app/requirements.txt
python -m streamlit run app/main.py --server.port 8503
```

Open <http://localhost:8503>. The left sidebar switches between the **Final presentation** and the **Occudo technical review**. Each page can still be run on its own (`app/dashboard.py`, `app/research_review.py`).

Both applications require the prepared **`app/data/` bundle** and shared `app/style.css`. The complete local project includes that bundle; a source-only Git checkout does not. Raw CRSP data are not needed to **view** the prepared dashboards. See [app/README.md](app/README.md) for bundle preparation and dependencies.

## Reproduce and validate

A full rerun requires the authorized local data, author package, frozen comparison tables, original H turnover input and the AQR HML Devil daily workbook (`data/aqr_hml_devil_daily.xlsx`, required by notebook I for the 15-strategy comparison). A source-only checkout needs the input-import step first; see the [reproduction guide](docs/reproduction.md).

```sh
python -m pip install -r requirements.txt
python validate_all.py
```

The validator executes notebooks A–K, the two original Skew-t add-ons, accounting/strategy tests and the original 112 stored metric comparisons. It writes the actual status and logs to `results/validation/`. It does **not** rerun every later exploratory script or rebuild the dashboard bundle.

To check existing outputs without rerunning A–K:

```sh
python validate_all.py --skip-pipeline
```

This still runs tests and comparisons; its status explicitly says existing pipeline outputs were used. Re-running notebooks can take time and updates their saved outputs. Do not mistake a prior validation record for proof that newly changed code has been fully rerun.

## Project layout

```text
app/                 Sponsor dashboard, research review, shared style, bundle builder
configs/             Reference record of the original research settings
data/                Local authorized inputs; excluded from Git apart from its guide
docs/                Reading guides, reproduction details, research notes, history
notebooks/           01–11: the original A–K research pipeline, in execution order
provenance/          Input hashes, source history and execution-study protocol
reports/             Final written-report / slide deliverables; see its README
results/             Generated research outputs and validation evidence; mostly local
scripts/             Data import, source export and separately grouped research scripts
src/p053/            Reusable portfolio, strategy, forecasting and execution calculations
tests/               Accounting, strategy, portability and implementation checks
run_all.py           Run A–K, or select one notebook
validate_all.py      Run the original pipeline and its validation checks
```

Output prefixes **A–K** match notebook stages; they are stable identifiers, not duplicate project versions. Historical output names are retained so saved comparisons and source fingerprints remain interpretable. In particular, `results/H_turnover_monthly.csv` is an **original required input**, not a file the pipeline regenerates.

## Reading the evidence

- **Selection history:** 1935–2023. The original candidate family was assessed on this observed history.
- **Recent extension:** January 2024–March 2026. This period has already been observed and is not an untouched holdout.
- **Implementation assumptions:** trading and borrow charges are stated scenarios. Capacity and temporary-impact estimates do not establish executable net performance.
- **Different specifications:** original selection results, daily-rule regime diagnostics and later exploratory studies must be labeled separately.

The [project map](docs/project_map.md) identifies the notebook and output behind each result. [Historical validation notes](docs/history/README.md) and [CHANGELOG.md](CHANGELOG.md) document earlier runs and development; they are not additional entry points.

## Sharing

`python scripts/make_source_bundle.py` creates a clean source-only export, including the application code, documentation and theme. It excludes authorized data, dashboard data, generated research results, environments and caches. It clears notebook outputs **in the exported copy only**. A teammate who only needs the dashboard also needs its permitted derived bundle; see [sharing instructions](app/README.md).
