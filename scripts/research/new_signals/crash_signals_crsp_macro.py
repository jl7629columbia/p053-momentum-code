"""Large-cap, trading-volume and macro signals for momentum crashes (exploratory; frozen results unchanged).

Follow-up to the December 1 MT review. The MT suggested (1) watching large-cap behavior, since momentum crashes are
driven by large stocks, (2) abnormal trading volume, since everyone exits at once, and (3) macro and rate events.

Signals, all known at the end of month t-1 and used for month t (direction of risk fixed in advance):
  Large caps (stock level, CRSP 2005 - Mar 2026)
    lc_rebound     cap-weighted month t-1 return of the largest fifth of losers minus the largest fifth of winners   higher
    lc_loser_share share of the loser leg's market cap in the 100 largest stocks at formation                       higher
  Volume
    vol_losers     median log abnormal dollar volume of loser stocks in t-1 (vs. their own prior 12 months)       higher
    vol_market     log total dollar volume of common stocks in t-1 minus its prior 12-month mean                  higher
    vol_losers_end median log ratio of loser dollar volume in the last 5 trading days to their month average     higher
  Macro (FRED, from 1990)
    vix            VIX at the end of t-1                                                                            higher
    vix_chg        change in VIX over t-1 (a falling VIX marks a rebound)                                           lower
    credit         Baa minus 10-year Treasury spread at the end of t-1                                              higher
    credit_chg     change in that spread over t-1 (tightening marks a recovery)                                     lower
    rate_chg       change in the 10-year Treasury yield over t-1 (rising rates hit long-duration winners)          higher
    fed_chg_3m     change in the federal funds rate over the three months to t-1                                    higher

Tests as in scripts/research/news/news_crash_signals.py: AUC for crash months (WML < -10%), walk-forward ridge logistic model
(DM2016 states vs. states + each group), and halving WML or DM2016 when a signal is in its top third so far.

Usage: python scripts/research/new_signals/crash_signals_crsp_macro.py
Needs data/USstock_daily_20050101_20260331.parquet, data/macro/fred_daily.csv (scripts/research/macro/macro_pull_fred.py)
and the A and B2 outputs in results/. Outputs: results/new_signals/.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "src"))
from p053.paths import DATA, RESULTS  # noqa: E402

spec = importlib.util.spec_from_file_location("news", PROJECT / "scripts" / "research" / "news" / "news_crash_signals.py")
nw = importlib.util.module_from_spec(spec); spec.loader.exec_module(nw)      # shared auc, walk_forward, top_third, perf_m

OUT = RESULTS / "new_signals"
CRSP = DATA / "USstock_daily_20050101_20260331.parquet"
EXPECTED = {"lc_rebound": "higher", "lc_loser_share": "higher", "vol_losers": "higher", "vol_market": "higher",
            "vol_losers_end": "higher", "vix": "higher", "vix_chg": "lower", "credit": "higher", "credit_chg": "lower",
            "rate_chg": "higher", "fed_chg_3m": "higher"}
GROUPS = {"large caps": ["lc_rebound", "lc_loser_share"], "volume": ["vol_losers", "vol_market", "vol_losers_end"],
          "macro": ["vix", "vix_chg", "credit", "credit_chg", "rate_chg", "fed_chg_3m"]}


def stock_month():
    """Per stock and month: compounded return, dollar volume, last-5-day dollar volume (cached)."""
    path = OUT / "crsp_stock_month.parquet"
    if path.exists():
        return pd.read_parquet(path)
    f = pq.ParquetFile(CRSP)
    parts = []
    for i in range(f.num_row_groups):
        d = f.read_row_group(i, columns=["PERMNO", "DlyCalDt", "DlyRet", "DlyPrcVol", "SecurityType", "ShareType"]).to_pandas()
        d = d[(d.SecurityType == "EQTY") & (d.ShareType == "NS")]
        d["DlyCalDt"] = pd.to_datetime(d.DlyCalDt)
        days = np.sort(d.DlyCalDt.unique())
        d["last5"] = d.DlyCalDt >= days[-5]
        d["dv"] = d.DlyPrcVol.abs().fillna(0.0)
        with np.errstate(divide="ignore"):
            d["lr"] = np.log1p(d.DlyRet.fillna(0.0).clip(lower=-0.999999))
        g = d.groupby("PERMNO").agg(lr=("lr", "sum"), dv=("dv", "sum"), n=("dv", "size"))
        g["dv_last5"] = d[d.last5].groupby("PERMNO").dv.sum()
        g["month"] = str(pd.Timestamp(days[-1]).to_period("M"))
        parts.append(g.reset_index())
        if i % 50 == 0:
            print(f"  CRSP month {g.month.iloc[0]} ({i + 1}/{f.num_row_groups})")
    m = pd.concat(parts, ignore_index=True)
    m["ret"] = np.expm1(m.pop("lr"))
    m.to_parquet(path, index=False)
    return m


def crsp_signals():
    m = stock_month()
    m["month"] = pd.PeriodIndex(m.month, freq="M")
    dv = m.pivot_table(index="month", columns="PERMNO", values="dv")
    ret = m.pivot_table(index="month", columns="PERMNO", values="ret")
    nday = m.pivot_table(index="month", columns="PERMNO", values="n")
    last5 = m.pivot_table(index="month", columns="PERMNO", values="dv_last5")
    with np.errstate(divide="ignore", invalid="ignore"):
        log_dv = np.log(dv.where(dv > 0))
        abn = log_dv - log_dv.rolling(12, min_periods=6).mean().shift(1)            # vs. own prior 12 months
        end = np.log((last5 / 5) / (dv / nday))                                    # last-week rate vs. month rate
    mkt = np.log(dv.sum(axis=1))
    vol_market = mkt - mkt.rolling(12, min_periods=12).mean().shift(1)

    h = pd.read_csv(RESULTS / "A_formation_holdings_12_2.csv", usecols=["month", "PERMNO", "dec10", "formation_cap"])
    h["month"] = pd.PeriodIndex(h.month, freq="M")
    h["rank"] = h.groupby("month").formation_cap.rank(ascending=False)
    rows = {}
    for t, g in h.groupby("month"):
        prev = t - 1
        if prev not in ret.index:
            continue
        los, win = g[g.dec10 == 1], g[g.dec10 == 10]
        big = lambda leg: leg[leg.formation_cap >= leg.formation_cap.quantile(0.8)]
        cw = lambda leg: np.average(ret.loc[prev].reindex(leg.PERMNO).fillna(0), weights=leg.formation_cap)
        a_l, e_l = abn.loc[prev].reindex(los.PERMNO), end.loc[prev].reindex(los.PERMNO)
        rows[t] = {"lc_rebound": cw(big(los)) - cw(big(win)),
                   "lc_loser_share": los.loc[los["rank"] <= 100, "formation_cap"].sum() / los.formation_cap.sum(),
                   "vol_losers": a_l.replace([np.inf, -np.inf], np.nan).median(),
                   "vol_losers_end": e_l.replace([np.inf, -np.inf], np.nan).median(),
                   "vol_market": vol_market.get(prev, np.nan)}
    return pd.DataFrame(rows).T


def macro_signals():
    f = pd.read_csv(DATA / "macro" / "fred_daily.csv", index_col=0, parse_dates=True)
    e = f.groupby(f.index.to_period("M")).last()                                 # values at the end of each month
    x = pd.DataFrame({"vix": e.VIXCLS, "vix_chg": e.VIXCLS.diff(), "credit": e.BAA10Y, "credit_chg": e.BAA10Y.diff(),
                      "rate_chg": e.DGS10.diff(), "fed_chg_3m": e.DFF.diff(3)})
    return x.shift(1)                                                            # end of t-1 -> month t


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    cal, mon, base = nw.load_returns()
    X = base.join(macro_signals(), how="left").join(crsp_signals(), how="left").astype(float)
    X.to_csv(OUT / "crsp_macro_monthly_signals.csv")
    y = (mon.WML < nw.CRASH).astype(float)

    rows = []
    for c in list(EXPECTED) + ["s2", "WML vol"]:
        s = X[c].dropna(); yy = y.reindex(s.index)
        d = EXPECTED.get(c, "higher")
        rows.append({"signal": c, "group": next((g for g, v in GROUPS.items() if c in v), "benchmark"), "expected direction": d,
                     "first month": str(s.index.min()), "months": len(s), "crash months": int(yy.sum()),
                     "AUC (expected direction)": nw.auc(s if d == "higher" else -s, yy),
                     "AUC of market variance, same months": nw.auc(X.s2.reindex(s.index), yy)})
    t1 = pd.DataFrame(rows); t1.to_csv(OUT / "auc.csv", index=False)

    states = ["IB", "s2", "IB x s2"]
    rows = []
    for group, fit_start, eval_start in [("macro", "1990-02", "2000-01"), ("large caps", "2006-03", "2012-01"), ("volume", "2006-03", "2012-01")]:
        models = {"M2: DM2016 states": states, f"M2 + {group}": states + GROUPS[group]}
        P = pd.DataFrame({k: nw.walk_forward(X, y, v, fit_start, eval_start) for k, v in models.items()}).dropna()
        for k in P:
            rows.append({"group": group, "training from": fit_start, "forecasts from": eval_start, "model": k, "months": len(P),
                         "crash months": int(y.reindex(P.index).sum()), "out-of-sample AUC": nw.auc(P[k], y.reindex(P.index))})
    t2 = pd.DataFrame(rows); t2.to_csv(OUT / "walk_forward.csv", index=False)

    tabs = []
    for c, d in EXPECTED.items():
        risk = X[c] if d == "higher" else -X[c]
        w = 1 - 0.5 * nw.top_third(risk.dropna())
        for strat in ["WML", "DM2016"]:
            r = pd.DataFrame({f"{strat} static": mon[strat], f"{strat}, half when {c} high": w * mon[strat]}).dropna()
            t = r.apply(nw.perf_m).T
            t["rule"], t["strategy"], t["share of months cut %"] = c, strat, [0.0, (w.reindex(r.index) < 1).mean() * 100]
            tabs.append(t)
    t3 = pd.concat(tabs); t3.to_csv(OUT / "position_rules.csv")

    pd.set_option("display.width", 230)
    print("EXPLORATORY: large-cap, volume and macro crash signals (gross returns, frozen results unchanged)\n")
    print("1. AUC for next-month crashes:"); print(t1.round(3).to_string(index=False), "\n")
    print("2. Walk-forward models:"); print(t2.round(3).to_string(index=False), "\n")
    print("3. Position rules (Sharpe, max DD):")
    print(t3[["strategy", "rule", "Sharpe", "Max drawdown %", "Worst month %", "Months"]].round(2).to_string())
    print(f"\nWritten to {OUT}")


if __name__ == "__main__":
    run()
