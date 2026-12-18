"""Figures for notebook A, adapted from momentum_hedging/codes/12-2_momentum_{monthly,daily}_plot.py.

The seven figures of the original plotting scripts are drawn for notebook A's corrected portfolios, at
the frequency set by FREQUENCY (monthly by default):
  01 long-short / long / short NAV with performance statistics
  02 IC and cumulative IC            03 Rank IC and cumulative Rank IC
  04 decile sorting test (table)     05 final NAV of each decile
  06 NAV curves of the ten deciles   07 IC by holding horizon

Differences from the original scripts (they follow notebook A, not the equal-weight backtest):
  * Portfolios are notebook A's value-weighted deciles (decile 10 = winners, decile 1 = losers),
    formed monthly. "Daily" means the same monthly portfolios observed every trading day; the
    original daily script rebalanced every day, which is a different strategy.
  * Returns are before trading costs (notebook A charges none; costs are in notebook D).
  * The z-score (1%/99% clipping, ddof=0 standardization) comes from notebook A's formation file.
  * Stock returns for IC come from notebook A's security/cash ledger, so delisting returns,
    frozen marks and post-delisting cash follow exactly the accounting of the portfolios.
  * IC and cumulative IC are drawn in two panels sharing the time axis, not on two y-axes.
  * The sorting test adds Newey-West t-statistics next to the IID ones.

Run as a script (`python -m p053.momentum_figures`) to build the IC cache from the ledger and save every
figure; notebook A calls the same functions. The signal z-score is read from notebook A's formation
file (A_formation_holdings_12_2.csv), where it is computed as in 12-2_momentum_daily_calculate.py.
"""

import json
import logging
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import stats


# =============================================================================
# Parameters
# =============================================================================

from .paths import ROOT, RESULTS as OUT, REPORTS  # Project directory; notebook A outputs and the IC cache.
FIG_DIR = REPORTS / "figures_A"  # Figures: FIG_DIR/{monthly,daily}/*.png|pdf.
TAG = "12_2"  # Output tag of notebook A (J = 12, K = 2).
FREQUENCY = "monthly"  # Figures drawn: "monthly" (holding-month returns) or "daily" (same portfolios, daily).

GROUP_COUNT = 10  # Decile GROUP_COUNT = winners (High), decile 1 = losers (Low).
HAC_LAGS = 3  # Newey-West lags for monthly means and daily return means (original scripts).
HAC_LAGS_DAILY_IC = 21  # Daily IC: the signal is fixed within a month, so use a one-month lag.
MAX_HORIZON = 5  # Horizon analysis: months (monthly) or trading days after formation (daily).
PERIODS_PER_YEAR = {"monthly": 12, "daily": 252}  # Annualization factors.
MIN_CROSS_SECTION = 3  # Minimum stocks for a cross-sectional correlation.
BATCH_SIZE = 1_000_000  # Ledger rows read per Parquet batch.
REBUILD_TOLERANCE = 1e-9  # Maximum error when rebuilding decile returns from stock rows.
DPI = 300  # PNG resolution; a vector PDF is saved as well.
LANG = "en"  # English figure text, matching the project reporting convention.

LEDGER_COLUMNS = [
    "date",  # Trading day.
    "dec10",  # Decile of the position.
    "PERMNO",  # Permanent security identifier.
    "month_start_weight",  # Weight at the start of the holding month.
    "carried_from_prior_month",  # Non-tradable position carried from the previous month.
    "security_open", "security_close",  # Security value before/after the day's return.
    "cash_open", "cash_close",  # Terminal (post-delisting) cash before/after the day.
    "delist_event",  # Delisting settled on this day.
]
DECILES = list(range(1, GROUP_COUNT + 1))

# Style of the original scripts, with an ordered ramp for the ten deciles.
PLOT_STYLE = {
    "font.family": ["Arial", "Arial Unicode MS", "Noto Sans CJK SC", "DejaVu Sans"],
    "font.size": 11, "axes.titlesize": 13, "axes.labelsize": 11, "axes.unicode_minus": False,
    "axes.linewidth": 0.8, "legend.fontsize": 10, "legend.frameon": True,
    "grid.color": "0.85", "grid.alpha": 0.45, "grid.linewidth": 0.7, "lines.linewidth": 1.4,
    "pdf.fonttype": 42, "svg.fonttype": "none",
}
COLORS = {"long_short": "#487faf", "long": "#dd8e63", "short": "#bf4b4b",
          "ic_bar": "#dd8e63", "ic_line": "#3d3a77", "rank_bar": "#98b8ef", "rank_line": "#d62728",
          "neutral": "#839baa", "high": "#bf4b4b", "low": "#3475a7"}
# Decile ramp: losers blue (dark -> light), middle grey, winners red (light -> dark),
# keeping the original scripts' "high = red, low = blue" convention.
DECILE_COLORS = ["#1f4e79", "#3475a7", "#6b9cc7", "#a3c2de", "#9a9a9a",
                 "#bdbdbd", "#e6a8a0", "#d6766d", "#bf4b4b", "#8c1c1c"]

TEXT = {
    "en": {
        "time": "Date",
        "nav": "NAV (start = 1)",
        "freq_word": {
            "monthly": "monthly",
            "daily": "daily"
        },
        "nav_title": "12-2 momentum, value-weighted, formed monthly, {obs} returns, before costs",
        "ls": "Long-short (D10 - D1)",
        "long": "Long (D10, winners)",
        "short": "Short (D1, losers)",
        "ic_title": "{metric} of the 12-2 momentum signal, {obs} (mean {mean:.2%}, NW t = {t:.2f})",
        "ic_bar": "{Obs} {metric}",
        "ic_cum": "Cumulative {metric}",
        "sort_title": "Decile sorting test ({obs} returns, before costs)",
        "final_title": "Final NAV of each decile ({obs} compounding, before costs)",
        "final_x": "Momentum decile",
        "final_y": "Final NAV",
        "curves_title": "NAV of the ten value-weighted momentum deciles (before costs)",
        "h_title": "IC by holding horizon",
        "h_x": {
            "monthly": "Holding horizon (months)",
            "daily": "Holding horizon (trading days after formation)"
        },
        "h_y": "Mean cross-sectional correlation (%)",
        "low": "Low (D1)",
        "high": "High (D10)",
        "hl": "High-Low"
    }
}


logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)  # Missing fonts fall back silently.


def _validate_parameters():
    """Reject invalid lags, horizons and annualization factors."""
    for name, value in {"group_count": GROUP_COUNT, "hac_lags": HAC_LAGS,
                        "hac_lags_daily_ic": HAC_LAGS_DAILY_IC, "max_horizon": MAX_HORIZON,
                        "min_cross_section": MIN_CROSS_SECTION, "batch_size": BATCH_SIZE,
                        "dpi": DPI, **PERIODS_PER_YEAR}.items():
        if not isinstance(value, (int, np.integer)) or isinstance(value, bool):
            raise ValueError(f"{name} must be an integer")
    if GROUP_COUNT < 2 or min(HAC_LAGS, HAC_LAGS_DAILY_IC) < 0 or MAX_HORIZON < 1 or MIN_CROSS_SECTION < 3:
        raise ValueError("Invalid group count, lag, horizon or cross-section size")
    if FREQUENCY not in PERIODS_PER_YEAR:
        raise ValueError("FREQUENCY must be 'monthly' or 'daily'")
    if len(DECILE_COLORS) != GROUP_COUNT or LANG not in TEXT or not REBUILD_TOLERANCE > 0:
        raise ValueError("Invalid language or tolerance")


# =============================================================================
# 1. Portfolio returns (from notebook A's CSV outputs)
# =============================================================================


def decile_returns(freq, out=OUT, tag=TAG, scenario="base"):
    """Wide table date x deciles 1..10 of notebook A's value-weighted decile returns."""
    if freq == "monthly":
        suffix = "" if scenario == "base" else "_terminal_loss100"
        d = pd.read_csv(Path(out) / f"A_deciles_monthly_{tag}{suffix}.csv", parse_dates=["date"])
        wide = d.pivot(index="date", columns="dec10", values="mmret")
    elif freq == "daily":
        d = pd.read_csv(Path(out) / f"A_deciles_daily_{tag}.csv", parse_dates=["date"],
                        usecols=["date", "ret", "dec10", "scenario"])
        wide = d.loc[d.scenario.eq(scenario)].pivot(index="date", columns="dec10", values="ret")
    else:
        raise ValueError("freq must be 'monthly' or 'daily'")
    wide = wide.reindex(columns=DECILES).sort_index()
    if wide.isna().any().any():
        raise ValueError("Missing decile returns")
    return wide


def portfolio_returns(deciles):
    """Deciles D1..D10 plus long-short (D10 - D1), long (D10) and short-only (-D1)."""
    r = deciles.copy()
    r.columns = [f"D{k}" for k in r.columns]
    r["long_short"] = r[f"D{GROUP_COUNT}"] - r["D1"]
    r["long"] = r[f"D{GROUP_COUNT}"]
    r["short_only"] = -r["D1"]
    return r


# =============================================================================
# 2. Statistics (same definitions as the original scripts)
# =============================================================================


def cumulative_nav(returns):
    """Compound finite returns from an initial NAV of one."""
    if not np.isfinite(returns.to_numpy()).all():
        raise ValueError("Cannot plot missing or non-finite returns")
    if (1 + returns <= 0).to_numpy().any():
        raise ValueError("A portfolio gross return is non-positive")
    return (1 + returns).cumprod()


def summarize(performance, periods_per_year):
    """Geometric return, volatility, mean/vol (rf = 0), max drawdown and win rate."""
    rows = []
    for name in performance.columns:
        series = performance[name].dropna()
        wealth = (1 + series).cumprod()
        peak = wealth.cummax().clip(lower=1)
        volatility = series.std(ddof=1) * np.sqrt(periods_per_year)
        annual = wealth.iloc[-1] ** (periods_per_year / len(series)) - 1
        if not bool(((1 + series) > 0).all()):
            annual = np.nan
        rows.append({"portfolio": name, "periods": len(series),
                     "cumulative_return": wealth.iloc[-1] - 1, "annual_return": annual,
                     "annual_volatility": volatility,
                     "mean_vol_ratio_zero_rf": series.mean() * periods_per_year / volatility,
                     "max_drawdown": (wealth / peak - 1).min(),
                     "win_rate": (series > 0).mean(), "mean_return": series.mean()})
    return pd.DataFrame(rows).set_index("portfolio")


def mean_statistics(series, lag=HAC_LAGS):
    """IID t-test and Newey-West (Bartlett) t-test of the mean."""
    values = np.asarray(pd.Series(series).dropna(), dtype=float)
    n = len(values)
    lag = min(lag, max(n - 1, 0))
    if n < 2:
        return {"mean": float(values[0]) if n else np.nan, "std": np.nan, "t_iid": np.nan,
                "p_iid": np.nan, "ir": np.nan, "n": n, "t_hac": np.nan, "p_hac_normal": np.nan,
                "hac_lags": lag}
    mean, std = values.mean(), values.std(ddof=1)
    t_iid = mean / (std / np.sqrt(n))
    centered = values - mean
    variance = np.dot(centered, centered) / n
    for step in range(1, lag + 1):
        variance += 2 * (1 - step / (lag + 1)) * np.dot(centered[step:], centered[:-step]) / n
    t_hac = mean / np.sqrt(max(variance, 0) / n)
    return {"mean": mean, "std": std, "t_iid": t_iid, "p_iid": 2 * stats.t.sf(abs(t_iid), n - 1),
            "ir": mean / std, "n": n, "t_hac": t_hac,
            "p_hac_normal": 2 * stats.norm.sf(abs(t_hac)), "hac_lags": lag}


def sorting_statistics(perf, lag=HAC_LAGS):
    names = [f"D{k}" for k in DECILES] + ["long_short"]
    return pd.DataFrame([{"portfolio": n, **mean_statistics(perf[n], lag)} for n in names]).set_index("portfolio")


# =============================================================================
# 3. Signal z-scores (computed in notebook A's formation step)
# =============================================================================


def formation_zscores(out=OUT, tag=TAG):
    """Formation targets with the z-score written by portfolio_accounting.form_targets().

    The z-score follows 12-2_momentum_daily_calculate.py: clip at the 1%/99% cross-sectional
    quantiles, then standardize with ddof=0, separately in each formation month.
    """
    formation = pd.read_csv(Path(out) / f"A_formation_holdings_{tag}.csv")
    if "z_score" not in formation.columns:
        raise ValueError("A_formation_holdings has no z_score column: rerun notebook A sections 1-2")
    return formation.loc[formation["z_score"].notna(), ["month", "PERMNO", "dec10", "momentum", "z_score"]]


# =============================================================================
# 4. Stock returns from the ledger and IC
# =============================================================================


def _row_corr(X, z):
    """Pearson correlation of each row of X with vector z, using finite entries only."""
    ok = np.isfinite(X)
    n = ok.sum(1)
    Z = np.where(ok, z[None, :], 0.0)
    Xc = np.where(ok, X, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mz, mx = Z.sum(1) / n, Xc.sum(1) / n
        dz = np.where(ok, Z - mz[:, None], 0.0)
        dx = np.where(ok, Xc - mx[:, None], 0.0)
        r = (dz * dx).sum(1) / np.sqrt((dz ** 2).sum(1) * (dx ** 2).sum(1))
    r[n < MIN_CROSS_SECTION] = np.nan
    return r, n


def _row_rank_corr(X, z):
    """Spearman correlation of each row of X with z (average ranks, finite entries only)."""
    out = np.full(len(X), np.nan)
    for i, row in enumerate(X):
        ok = np.isfinite(row)
        if ok.sum() >= MIN_CROSS_SECTION:
            out[i] = stats.spearmanr(z[ok], row[ok]).statistic
    return out


def month_stock_returns(frame):
    """Per-stock results for one holding month of the ledger (all deciles).

    Returns
    -------
    monthly : DataFrame indexed by PERMNO with the month's return (end value / start value - 1, the
              start value being the month-start weight, end value = security + terminal cash) and
              whether a delisting event occurred.
    daily   : DataFrame date x PERMNO of daily returns ((security + cash) close / open - 1).
    decile_check : Series dec10 -> month return rebuilt from the stock rows.
    """
    f = frame.copy()
    f["v_open"] = f["security_open"] + f["cash_open"]
    f["v_close"] = f["security_close"] + f["cash_close"]
    last_date = f.groupby(["dec10", "PERMNO"])["date"].transform("max")
    end = f.loc[f["date"].eq(last_date)].set_index(["dec10", "PERMNO"])
    start = end["month_start_weight"]
    term = f.groupby(["dec10", "PERMNO"])["delist_event"].any()
    pos = pd.DataFrame({"start": start, "end": end["v_close"], "terminal": term.reindex(end.index)})
    decile_check = pos.groupby(level="dec10").apply(lambda g: g["end"].sum() / g["start"].sum() - 1)
    pos = pos.loc[pos["start"] > 0]
    pos["ret"] = pos["end"] / pos["start"] - 1
    pos = pos.reset_index()
    # A stock can sit in two deciles (carried in one, new target in another): its return is the same.
    spread = pos.groupby("PERMNO")["ret"].agg(lambda s: s.max() - s.min())
    if (spread > REBUILD_TOLERANCE).any():
        raise ValueError("Same stock has different returns in two deciles")
    monthly = pos.groupby("PERMNO").agg(ret=("ret", "first"), terminal=("terminal", "any"))
    g = f.loc[f["v_open"] > 0].drop_duplicates(["date", "PERMNO"])
    daily = (g["v_close"] / g["v_open"] - 1).set_axis(pd.MultiIndex.from_frame(g[["date", "PERMNO"]]))
    daily = daily.unstack("PERMNO").sort_index()
    return monthly, daily, decile_check


def month_ic(monthly, daily, zm):
    """IC rows for one holding month. zm: formation targets with PERMNO, dec10, z_score."""
    zm = zm.set_index("PERMNO")
    ids = zm.index
    r = monthly["ret"].reindex(ids)
    ok = r.notna()
    z = zm["z_score"]
    month_row = {"n": int(ok.sum()), "missing": int((~ok).sum()),
                 "ic": z[ok].corr(r[ok]), "rank_ic": z[ok].corr(r[ok], method="spearman"),
                 "spread_D10_D1": r[zm["dec10"].eq(GROUP_COUNT) & ok].mean() - r[zm["dec10"].eq(1) & ok].mean()}
    X = daily.reindex(columns=ids).to_numpy()
    zv = z.to_numpy()
    ic, n = _row_corr(X, zv)
    daily_rows = pd.DataFrame({"n": n, "ic": ic, "rank_ic": _row_rank_corr(X, zv)}, index=daily.index)
    # Cumulative return over the first k trading days after formation (daily horizon diagnostic).
    cum = (1 + daily.reindex(columns=ids)).cumprod() - 1
    horizon = []
    for k in range(1, min(MAX_HORIZON, len(cum)) + 1):
        rk = cum.iloc[k - 1]
        okk = rk.notna()
        horizon.append({"horizon": k, "n": int(okk.sum()), "missing": int((~okk).sum()),
                        "ic": z[okk].corr(rk[okk]), "rank_ic": z[okk].corr(rk[okk], method="spearman"),
                        "spread_D10_D1": rk[zm["dec10"].eq(GROUP_COUNT) & okk].mean() - rk[zm["dec10"].eq(1) & okk].mean()})
    return month_row, daily_rows, pd.DataFrame(horizon)


def iter_ledger_months(path, batch_size=BATCH_SIZE):
    """Yield (holding month, ledger rows) from the Parquet ledger in file order."""
    pending = None
    for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_size, columns=LEDGER_COLUMNS):
        d = batch.to_pandas()
        d["date"] = pd.to_datetime(d["date"])
        d["PERMNO"] = d["PERMNO"].astype("int64")          # ledger stores int32; formation file is int64
        if pending is not None:
            d = pd.concat([pending, d], ignore_index=True)
        period = d["date"].dt.to_period("M")
        if not period.is_monotonic_increasing:
            raise ValueError("Ledger is not ordered by month")
        last = period.iloc[-1]
        for month, frame in d.loc[period != last].groupby(period[period != last], sort=True):
            yield month, frame
        pending = d.loc[period == last].copy()
    if pending is not None and len(pending):
        yield pending["date"].iloc[0].to_period("M"), pending


def monthly_horizon(stock_month, zscores, max_h=MAX_HORIZON):
    """IC of the formation signal with cumulative returns over months m .. m+h-1.

    A stock absent from the ledger after a delisting event earns zero (its proceeds are cash, as in
    notebook A). Otherwise an absent stock-month is missing and the stock is dropped for that horizon.
    """
    ret = stock_month.pivot(index="month", columns="PERMNO", values="ret").sort_index()
    months = pd.period_range(ret.index.min(), ret.index.max(), freq="M")
    ret = ret.reindex(months)
    term = (stock_month.pivot(index="month", columns="PERMNO", values="terminal")
            .reindex(index=months, columns=ret.columns).fillna(False).astype(bool))
    dead_before = term.astype(int).cummax().shift(1).fillna(0).astype(bool)
    eff = ret.where(ret.notna() | ~dead_before, 0.0)
    rows, cohorts = [], []
    zs = {m: g for m, g in zscores.groupby("month")}
    for h in range(1, max_h + 1):
        gross = pd.DataFrame(1.0, index=months, columns=ret.columns)
        for s in range(h):
            gross = gross * (1 + eff.shift(-s))
        fwd = gross - 1
        for m in months[: len(months) - h + 1]:
            zm = zs.get(str(m))
            if zm is None:
                continue
            zm = zm.set_index("PERMNO")
            r = fwd.loc[m].reindex(zm.index)
            ok = r.notna()
            cohorts.append({"horizon": h, "month": str(m), "n": int(ok.sum()), "missing": int((~ok).sum()),
                            "ic": zm["z_score"][ok].corr(r[ok]),
                            "rank_ic": zm["z_score"][ok].corr(r[ok], method="spearman"),
                            "spread_D10_D1": r[zm["dec10"].eq(GROUP_COUNT) & ok].mean() - r[zm["dec10"].eq(1) & ok].mean()})
    cohorts = pd.DataFrame(cohorts)
    return horizon_table(cohorts), cohorts


def horizon_table(cohorts):
    rows = []
    for h, c in cohorts.groupby("horizon"):
        lag = max(HAC_LAGS, int(h) - 1)
        a, b = mean_statistics(c["ic"], lag), mean_statistics(c["rank_ic"], lag)
        rows.append({"horizon": int(h), "ic_mean": a["mean"], "ic_t_hac": a["t_hac"],
                     "rank_ic_mean": b["mean"], "rank_ic_t_hac": b["t_hac"],
                     "mean_spread_D10_D1": c["spread_D10_D1"].mean(), "cohorts": len(c),
                     "hac_lags": a["hac_lags"], "missing_stock_cohorts": int(c["missing"].sum())})
    return pd.DataFrame(rows)


def build_ic_cache(out=OUT, tag=TAG, ledger=None, months_iter=None, verbose=True):
    """Compute monthly/daily IC and horizon tables from the ledger and save them as CSV.

    months_iter: optional iterable of (month, frame) for testing without pyarrow.
    """
    out = Path(out)
    _validate_parameters()
    zscores = formation_zscores(out, tag)
    zs = {m: g for m, g in zscores.groupby("month")}
    ref = pd.read_csv(out / f"A_deciles_monthly_{tag}.csv", parse_dates=["date"])
    ref = ref.assign(month=ref["date"].dt.to_period("M").astype(str)).set_index(["month", "dec10"])["mmret"]
    if months_iter is None:
        months_iter = iter_ledger_months(ledger or out / f"A_holdings_daily_{tag}.parquet")
    month_rows, daily_rows, dh_rows, stock_rows, max_err = [], [], [], [], 0.0
    for month, frame in months_iter:
        monthly, daily, check = month_stock_returns(frame)
        expected = ref.xs(str(month), level="month").reindex(check.index)
        max_err = max(max_err, float((check - expected).abs().max()))
        stock_rows.append(monthly.reset_index().assign(month=str(month)))
        zm = zs.get(str(month))
        if zm is None:
            continue
        mrow, drows, hrows = month_ic(monthly, daily, zm)
        month_rows.append({"month": str(month), **mrow})
        daily_rows.append(drows)
        dh_rows.append(hrows.assign(month=str(month)))
        if verbose and month.month == 12:
            print(f"IC computed through {month}", flush=True)
    if max_err > REBUILD_TOLERANCE:
        raise ValueError(f"Ledger stock returns do not rebuild the decile returns (max error {max_err:.2e})")
    ic_m = pd.DataFrame(month_rows)
    ic_d = pd.concat(daily_rows).reset_index()
    dh_cohorts = pd.concat(dh_rows, ignore_index=True)
    stock_month = pd.concat(stock_rows, ignore_index=True)
    stock_month["month"] = pd.PeriodIndex(stock_month["month"], freq="M")
    mh, mh_cohorts = monthly_horizon(stock_month, zscores.assign(month=zscores["month"].astype(str)))
    dh = horizon_table(dh_cohorts)
    ic_m.to_csv(out / f"A_ic_monthly_{tag}.csv", index=False)
    ic_d.to_csv(out / f"A_ic_daily_{tag}.csv", index=False)
    mh.to_csv(out / f"A_horizon_monthly_{tag}.csv", index=False)
    dh.to_csv(out / f"A_horizon_daily_{tag}.csv", index=False)
    mh_cohorts.to_csv(out / f"A_horizon_cohorts_monthly_{tag}.csv", index=False)
    dh_cohorts.to_csv(out / f"A_horizon_cohorts_daily_{tag}.csv", index=False)
    check = {"holding_months": len(ic_m), "trading_days": len(ic_d),
             "max_decile_rebuild_error": max_err,
             "monthly_ic_missing_stock_months": int(ic_m["missing"].sum()),
             "monthly_ic_stock_months": int(ic_m["n"].sum()),
             "note": "Stock returns are notebook A ledger values: missing ordinary returns are frozen marks "
                     "(0%), delisting proceeds are cash, base case for missing delisting returns."}
    (out / f"A_ic_validation_{tag}.json").write_text(json.dumps(check, indent=2), encoding="utf-8")
    return check


def load_ic(freq, out=OUT, tag=TAG):
    if freq == "monthly":
        ic = pd.read_csv(Path(out) / f"A_ic_monthly_{tag}.csv")
        ic.index = pd.PeriodIndex(ic["month"], freq="M").to_timestamp("M")
    else:
        ic = pd.read_csv(Path(out) / f"A_ic_daily_{tag}.csv", parse_dates=["date"]).set_index("date")
    hz = pd.read_csv(Path(out) / f"A_horizon_{freq}_{tag}.csv")
    return ic, hz


def ic_cache_exists(out=OUT, tag=TAG):
    names = [f"A_ic_monthly_{tag}.csv", f"A_ic_daily_{tag}.csv",
             f"A_horizon_monthly_{tag}.csv", f"A_horizon_daily_{tag}.csv"]
    return all((Path(out) / n).exists() for n in names)


# =============================================================================
# 5. Figures
# =============================================================================


def _apply_style():
    plt.rcParams.update(PLOT_STYLE)


def _time_axis(axis, dates, freq, lang):
    axis.xaxis.set_major_locator(mdates.YearLocator(2))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    pad = pd.Timedelta(days=90 if freq == "monthly" else 10)
    axis.set_xlim(dates.min() - pad, dates.max() + pad)
    axis.grid(True)
    axis.set_axisbelow(True)


def _stats_label(name, m, freq):
    return (f"{name}  |  Total {m['cumulative_return']:.2%}  |  Ann. {m['annual_return']:.2%}  |  "
            f"Vol. {m['annual_volatility']:.2%}  |  Sharpe (rf=0) {m['mean_vol_ratio_zero_rf']:.2f}  |  "
            f"Max DD {m['max_drawdown']:.2%}  |  Win {m['win_rate']:.2%}")


def fig_nav(perf, summary, freq, lang=LANG):
    _apply_style()
    T = TEXT[lang]
    nav = cumulative_nav(perf[["long_short", "long", "short_only"]])
    fig, ax = plt.subplots(figsize=(14.2, 7.2))
    fig.text(0.5, 0.935, T["nav_title"].format(obs=T["freq_word"][freq]), ha="center", fontsize=13)
    handles, labels = [], []
    for col, name, color in [("long_short", T["ls"], "long_short"), ("long", T["long"], "long"),
                             ("short_only", T["short"], "short")]:
        (line,) = ax.plot(nav.index, nav[col], color=COLORS[color], label=name)
        handles.append(line)
        labels.append(_stats_label(name, summary.loc[col], freq))
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.90), ncol=1,
               frameon=False, fontsize=9.3, labelspacing=0.85)
    ax.axhline(1, color="0.4", linestyle="--", linewidth=0.8)
    ax.set_ylabel(T["nav"])
    ax.set_xlabel(T["time"])
    _time_axis(ax, nav.index, freq, lang)
    fig.subplots_adjust(left=0.07, right=0.97, bottom=0.11, top=0.73)
    return fig


def fig_ic(ic, freq, rank=False, lang=LANG):
    """Two panels sharing the time axis: per-period IC bars (top) and cumulative IC (bottom)."""
    _apply_style()
    T = TEXT[lang]
    col = "rank_ic" if rank else "ic"
    metric = "Rank IC" if rank else "IC"
    values = ic[col].dropna()
    st = mean_statistics(values, HAC_LAGS if freq == "monthly" else HAC_LAGS_DAILY_IC)
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(14.2, 7.2), sharex=True,
                                      gridspec_kw={"height_ratios": [1.3, 1], "hspace": 0.08})
    width = 20 if freq == "monthly" else 0.8
    obs_word = T["freq_word"][freq]
    top.bar(values.index, values, width=width, color=COLORS["rank_bar" if rank else "ic_bar"],
            label=T["ic_bar"].format(Obs=obs_word.capitalize() if lang == "en" else obs_word, metric=metric))
    top.axhline(0, color="0.55", linewidth=0.9)
    top.set_ylabel(metric)
    top.legend(loc="upper left")
    top.set_title(T["ic_title"].format(metric=metric, obs=obs_word, mean=st["mean"], t=st["t_hac"]))
    bottom.plot(values.index, values.cumsum(), color=COLORS["rank_line" if rank else "ic_line"],
                label=T["ic_cum"].format(metric=metric))
    bottom.axhline(0, color="0.55", linewidth=0.9)
    bottom.set_ylabel(T["ic_cum"].format(metric=metric))
    bottom.set_xlabel(T["time"])
    bottom.legend(loc="upper left")
    for a in (top, bottom):
        _time_axis(a, values.index, freq, lang)
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.10, top=0.93)
    return fig


def fig_sorting(statistics, freq, lang=LANG):
    _apply_style()
    T = TEXT[lang]
    order = [f"D{k}" for k in DECILES] + ["long_short"]
    s = statistics.loc[order]
    rows = [[f"{v * 100:.2f}" for v in s["mean"]], [f"{v * 100:.2f}" for v in s["std"]],
            [f"{v:.2f}" for v in s["t_iid"]], [f"{v:.3f}" for v in s["p_iid"]],
            [f"{v:.2f}" for v in s["t_hac"]], [f"{v:.3f}" for v in s["p_hac_normal"]]]
    labels = [T["low"]] + [f"D{k}" for k in range(2, 10)] + [T["high"], T["hl"]]
    fig, ax = plt.subplots(figsize=(14.2, 4.2))
    ax.set_title(T["sort_title"].format(obs=T["freq_word"][freq]), pad=14)
    ax.axis("off")
    lag = int(s["hac_lags"].iloc[0])
    table = ax.table(cellText=rows,
                     rowLabels=["Mean (%)", "Std (%)", "t (IID)", "p (IID)", f"t (NW, {lag} lags)", "p (NW)"],
                     colLabels=labels, cellLoc="center", rowLoc="center", bbox=[0.06, 0.02, 0.94, 0.88])
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    for cell in table.get_celld().values():
        cell.set_facecolor("white")
        cell.set_edgecolor("0.7")
        cell.set_linewidth(0.5)
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.04, top=0.88)
    return fig


def fig_final_nav(perf, freq, lang=LANG):
    _apply_style()
    T = TEXT[lang]
    names = [f"D{k}" for k in DECILES]
    final = cumulative_nav(perf[names]).iloc[-1]
    colors = [COLORS["low"]] + [COLORS["neutral"]] * 8 + [COLORS["high"]]
    fig, ax = plt.subplots(figsize=(13.8, 7.0))
    bars = ax.bar(names, final, color=colors, alpha=0.95)
    ax.bar_label(bars, fmt="%.4f", padding=5, fontsize=11)
    ax.axhline(1, color="0.45", linestyle="--", linewidth=0.8)
    ax.set(title=T["final_title"].format(obs=T["freq_word"][freq]), xlabel=T["final_x"], ylabel=T["final_y"])
    ax.set_xticks(range(10), [T["low"]] + names[1:9] + [T["high"]])
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    ax.margins(y=0.15)
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.11, top=0.91)
    return fig


def fig_decile_curves(perf, freq, lang=LANG):
    _apply_style()
    T = TEXT[lang]
    names = [f"D{k}" for k in DECILES]
    nav = cumulative_nav(perf[names])
    fig, ax = plt.subplots(figsize=(14.2, 7.2))
    for k, name in enumerate(names):
        label = {"D1": "D1 (Low)", "D10": "D10 (High)"}.get(name, name)
        ax.plot(nav.index, nav[name], color=DECILE_COLORS[k], label=label,
                linewidth=1.8 if name in ("D1", "D10") else 1.1)
    for name, k in [("D1", 0), ("D10", 9)]:
        ax.annotate(name, (nav.index[-1], nav[name].iloc[-1]), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=10, color="0.15")
    ax.axhline(1, color="0.5", linestyle="--", linewidth=0.8)
    ax.set(title=T["curves_title"], ylabel=T["nav"], xlabel=T["time"])
    ax.legend(loc="upper left", ncol=2)
    _time_axis(ax, nav.index, freq, lang)
    ax.set_xlim(right=nav.index.max() + pd.Timedelta(days=300 if freq == "monthly" else 200))
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.11, top=0.92)
    return fig


def fig_horizon(horizons, freq, lang=LANG):
    _apply_style()
    T = TEXT[lang]
    pos = np.arange(len(horizons))
    fig, ax = plt.subplots(figsize=(13.8, 7.0))
    ax.set_title(T["h_title"])
    for offset, col, tcol, label, color in [(-0.18, "ic_mean", "ic_t_hac", "IC mean", "ic_bar"),
                                            (0.18, "rank_ic_mean", "rank_ic_t_hac", "Rank IC mean", "rank_bar")]:
        bars = ax.bar(pos + offset, horizons[col] * 100, width=0.36, color=COLORS[color], label=label)
        ax.bar_label(bars, labels=[f"{v * 100:.2f}%\n(t={t:.2f})" for v, t in zip(horizons[col], horizons[tcol])],
                     padding=5, fontsize=9.5)
    ax.axhline(0, color="0.45", linewidth=0.8)
    ax.set_xticks(pos, horizons["horizon"].astype(str))
    ax.set(xlabel=T["h_x"][freq], ylabel=T["h_y"])
    ax.legend(loc="best")
    ax.grid(True)
    ax.set_axisbelow(True)
    ax.margins(y=0.2)
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.11, top=0.92)
    return fig


STEMS = ["01_long_short_nav", "02_ic_cumulative_ic", "03_rank_ic_cumulative_rank_ic",
         "04_quantile_sorting_test", "05_final_group_nav", "06_group_nav_curves", "07_factor_horizon"]


def make_figures(freq=FREQUENCY, out=OUT, tag=TAG, fig_dir=FIG_DIR, lang=LANG, save=True):
    """Build the seven figures at one frequency (default FREQUENCY). Returns (figures, summary, sorting stats)."""
    _validate_parameters()
    perf = portfolio_returns(decile_returns(freq, out, tag))
    ppy = PERIODS_PER_YEAR[freq]
    summary = summarize(perf, ppy)
    sort_stats = sorting_statistics(perf)
    figs = {STEMS[0]: fig_nav(perf, summary, freq, lang)}
    if ic_cache_exists(out, tag):
        ic, hz = load_ic(freq, out, tag)
        figs[STEMS[1]] = fig_ic(ic, freq, False, lang)
        figs[STEMS[2]] = fig_ic(ic, freq, True, lang)
    figs[STEMS[3]] = fig_sorting(sort_stats, freq, lang)
    figs[STEMS[4]] = fig_final_nav(perf, freq, lang)
    figs[STEMS[5]] = fig_decile_curves(perf, freq, lang)
    if ic_cache_exists(out, tag):
        figs[STEMS[6]] = fig_horizon(hz, freq, lang)
    if save:
        d = Path(fig_dir) / freq
        d.mkdir(parents=True, exist_ok=True)
        for stem, fig in figs.items():
            fig.savefig(d / f"{stem}.png", dpi=DPI, bbox_inches="tight")
            fig.savefig(d / f"{stem}.pdf", bbox_inches="tight")
        summary.to_csv(Path(out) / f"A_figure_summary_{freq}_{tag}.csv")
        sort_stats.to_csv(Path(out) / f"A_sorting_test_{freq}_{tag}.csv")
    return figs, summary, sort_stats


# =============================================================================
# 6. Run: build the IC cache and save the figures
# =============================================================================


def main():
    plt.switch_backend("Agg")
    if not ic_cache_exists():
        print("Building IC cache from the ledger (reads A_holdings_daily_12_2.parquet; a few minutes)")
        print(json.dumps(build_ic_cache(), indent=2))
    figs, _, _ = make_figures(FREQUENCY)
    for f in figs.values():
        plt.close(f)
    print(f"{FREQUENCY}: {len(figs)} figures saved to {FIG_DIR / FREQUENCY}")


if __name__ == "__main__":
    main()
