"""Test RavenPack news aggregates as momentum crash signals (exploratory; frozen main results unchanged).

Reads data/ravenpack/ from news_pull_ravenpack.py and results/ from the validated A-K run. No WRDS needed.

Signals (all known at the end of month t-1, used for month t):
  market  : mean event sentiment, share of negative events and log event count, all companies
  legs    : mean event sentiment and stories per stock for the loser and winner deciles held in month t,
            measured on news in month t-1 (the formation month)
  "chg"   : the value minus its own mean over the previous 12 months (news shock)
Crash month: WML below -10% (as in notebook H).

Three tests, following notebooks F and H:
  1. AUC of each raw signal for next-month crashes, next to market variance and WML volatility
  2. Walk-forward ridge logistic model refit each January: DM2016 states (M2) vs. M2 + news
  3. Position rules: halve WML or DM2016 when a signal is in the top third of its own history so far

Usage: python scripts/research/news/news_crash_signals.py
Outputs: results/news/*.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "src"))
from p053.paths import DATA, RESULTS  # noqa: E402

RP = DATA / "ravenpack"
OUT = RESULTS / "news"
CRASH, LAMBDA, WARMUP = -0.10, 1.0, 24
# Direction in which a higher value is expected to mean more crash risk (fixed before looking at results).
EXPECTED = {
    "mkt_sent": "lower", "mkt_sent_chg": "higher", "mkt_neg_share": "higher", "mkt_log_n_chg": "higher",
    "los_sent": "higher", "los_sent_chg": "higher", "los_minus_win_sent": "higher", "los_stories_chg": "higher",
}


# ------------------------------------------------------------------ helpers (as in notebook H)
def auc(score, y):
    d = pd.DataFrame({"s": score, "y": y}).dropna()
    pos, n1 = d.y == 1, int((d.y == 1).sum())
    n0 = len(d) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(d.s)
    return (r[pos.values].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def logit_fit(X, yy, lam=LAMBDA, iters=100):
    Z = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(Z.shape[1])
    P = lam * np.eye(Z.shape[1]); P[0, 0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-Z @ b))
        H = Z.T @ (Z * (p * (1 - p))[:, None]) + P
        step = np.linalg.solve(H, Z.T @ (yy - p) - P @ b)
        b += step
        if np.abs(step).max() < 1e-10:
            break
    return b


def walk_forward(X, y, cols, fit_start, eval_start):
    d = X[cols].join(y.rename("y")).loc[fit_start:].dropna()
    prob = pd.Series(np.nan, index=d.index)
    for yr in range(int(eval_start[:4]), d.index[-1].year + 1):
        tr, te = d.loc[:f"{yr - 1}-12"], d.loc[f"{yr}-01":f"{yr}-12"]
        if len(te) == 0 or tr.y.sum() == 0:
            continue
        mu, sd = tr[cols].mean(), tr[cols].std().replace(0, 1)
        b = logit_fit(((tr[cols] - mu) / sd).values, tr.y.values)
        prob.loc[te.index] = 1 / (1 + np.exp(-(b[0] + ((te[cols] - mu) / sd).values @ b[1:])))
    return prob.loc[eval_start:]


def top_third(sig):
    q = sig.expanding(WARMUP).quantile(2 / 3)
    return pd.Series(np.where(sig > q, 1.0, 0.0), index=sig.index).where(q.notna())


def perf_m(r):
    r = r.dropna()
    w = (1 + r).cumprod()
    return pd.Series({"Ann. return %": r.mean() * 1200, "Ann. vol %": r.std() * np.sqrt(12) * 100,
                      "Sharpe": r.mean() / r.std() * np.sqrt(12), "Max drawdown %": (w / w.cummax().clip(lower=1) - 1).min() * 100,
                      "Worst month %": r.min() * 100, "Crash months": int((r < CRASH).sum()), "Months": len(r)})


def chg(s, window=12):
    return s - s.rolling(window, min_periods=window).mean().shift(1)


# ------------------------------------------------------------------ data
def trading_month(dates, calendar):
    """Month of the first trading day on or after each New York date (later news rolls forward)."""
    pos = calendar.searchsorted(pd.DatetimeIndex(dates))
    ok = pos < len(calendar)
    out = pd.Series(pd.NaT, index=range(len(dates)), dtype="datetime64[ns]")
    out[ok] = calendar[pos[ok]]
    return out.dt.to_period("M").values


def load_returns():
    b2 = pd.read_csv(RESULTS / "B2_strategies_daily.csv", index_col=0, parse_dates=True)
    cal = b2.index
    m = b2.index.to_period("M")
    comp = lambda r: (1 + r).groupby(m).prod() - 1
    mon = pd.DataFrame({"WML": comp(b2.WML_ret), "DM2016": comp(b2.r_DM2016_realtime.fillna(0))})
    mkt = b2.mkt_excess + b2.rf
    s2 = (mkt.rolling(126).var() * 252).groupby(m).last().shift(1)          # known at the end of t-1
    wvol = (b2.WML_ret.rolling(126).std() * np.sqrt(252)).groupby(m).last().shift(1)
    ib = b2.Ib_bear.groupby(m).first()                                       # known at the start of t
    base = pd.DataFrame({"IB": ib, "s2": s2, "IB x s2": ib * s2, "WML vol": wvol})
    return cal, mon, base


def market_signals(cal):
    files = sorted(RP.glob("market_day_*.parquet"))
    if not files:
        sys.exit(f"No RavenPack files in {RP}: run scripts/research/news/news_pull_ravenpack.py first.")
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    d[["n", "s_sum", "n_neg"]] = d[["n", "s_sum", "n_neg"]].astype(float)   # WRDS returns numeric sums as objects
    d["month"] = trading_month(d.ny_date, cal)
    g = d.dropna(subset=["month"]).groupby("month")[["n", "s_sum", "n_neg"]].sum()
    x = pd.DataFrame({"mkt_sent": g.s_sum / g.n, "mkt_neg_share": g.n_neg / g.n, "mkt_log_n": np.log(g.n)})
    x["mkt_sent_chg"], x["mkt_log_n_chg"] = chg(x.mkt_sent), chg(x.mkt_log_n)
    x.index = pd.PeriodIndex(x.index, freq="M")
    return x.shift(1, freq="M")                                              # news in t-1 -> month t


def leg_signals(cal):
    files = sorted(RP.glob("legs_day_*.parquet"))
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    d[["n", "s_sum", "n_neg"]] = d[["n", "s_sum", "n_neg"]].astype(float)
    link = pd.read_parquet(RP / "rp_link.parquet")
    d = d.merge(link, on="rp_entity_id")
    d = d[(d.ny_date >= d.link_start) & (d.ny_date <= d.link_end)]
    d["news_month"] = trading_month(d.ny_date, cal)
    news = d.groupby(["permno", "rp_entity_id", "news_month"], as_index=False)[["n", "s_sum", "n_neg"]].sum()
    h = pd.read_csv(RESULTS / "A_formation_holdings_12_2.csv", usecols=["month", "PERMNO", "dec10"])
    h = h[h.dec10.isin([1, 10])].rename(columns={"PERMNO": "permno"})
    h["month"] = pd.PeriodIndex(h.month, freq="M")
    h["news_month"] = h.month - 1
    size = h.groupby(["month", "dec10"]).permno.nunique()
    x = h.merge(news, on=["permno", "news_month"], how="left")
    x = x.dropna(subset=["rp_entity_id"]).drop_duplicates(["month", "dec10", "rp_entity_id"])
    g = x.groupby(["month", "dec10"])[["n", "s_sum"]].sum()
    cov = x.groupby(["month", "dec10"]).permno.nunique() / size
    leg = pd.DataFrame({"sent": g.s_sum / g.n, "stories": g.n / size, "coverage": cov}).unstack("dec10")
    out = pd.DataFrame({"los_sent": leg[("sent", 1)], "win_sent": leg[("sent", 10)],
                        "los_stories": leg[("stories", 1)], "los_coverage": leg[("coverage", 1)]})
    out["los_minus_win_sent"] = out.los_sent - out.win_sent
    out["los_sent_chg"], out["los_stories_chg"] = chg(out.los_sent), chg(np.log(out.los_stories))
    return out


# ------------------------------------------------------------------ tests
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    cal, mon, base = load_returns()
    X = base.join(market_signals(cal), how="left")
    legs_ok = (RP / "rp_link.parquet").exists() and any(RP.glob("legs_day_*.parquet"))
    if legs_ok:
        X = X.join(leg_signals(cal), how="left")
    X = X.astype(float)
    X.to_csv(OUT / "news_monthly_signals.csv")
    y = (mon.WML < CRASH).astype(float)
    news_cols = [c for c in EXPECTED if c in X]

    # 1. AUC of raw signals, each on the months where it exists
    rows = []
    for c in news_cols + ["s2", "WML vol", "IB x s2"]:
        s = X[c].dropna()
        yy = y.reindex(s.index)
        rows.append({"signal": c, "expected direction": EXPECTED.get(c, "higher"), "first month": str(s.index.min()),
                     "months": len(s), "crash months": int(yy.sum()),
                     "AUC (raw)": auc(s, yy), "AUC (expected direction)": auc(s if EXPECTED.get(c, "higher") == "higher" else -s, yy),
                     "AUC of market variance, same months": auc(X.s2.reindex(s.index), yy)})
    t1 = pd.DataFrame(rows)
    t1.to_csv(OUT / "news_auc.csv", index=False)

    # 2. Walk-forward models
    mkt_news = [c for c in ["mkt_sent_chg", "mkt_neg_share", "mkt_log_n_chg"] if c in X]
    leg_news = [c for c in ["los_sent_chg", "los_minus_win_sent", "los_stories_chg"] if c in X]
    models = {"M2: DM2016 states": ["IB", "s2", "IB x s2"], "M2 + market news": ["IB", "s2", "IB x s2"] + mkt_news}
    specs = [("2000-02", "2008-01")]
    if leg_news:
        models["M2 + momentum-leg news"] = ["IB", "s2", "IB x s2"] + leg_news
        specs.append(("2007-03", "2012-01"))
    rows = []
    for fit_start, eval_start in specs:
        P = pd.DataFrame({k: walk_forward(X, y, v, fit_start, eval_start) for k, v in models.items()
                          if not (k.endswith("leg news") and fit_start < "2007")}).dropna()
        for k in P:
            rows.append({"training from": fit_start, "forecasts from": eval_start, "model": k,
                         "months": len(P), "crash months": int(y.reindex(P.index).sum()), "out-of-sample AUC": auc(P[k], y.reindex(P.index))})
    t2 = pd.DataFrame(rows)
    t2.to_csv(OUT / "news_walk_forward.csv", index=False)

    # 3. Position rules: halve exposure when the signal (risk direction) is in its top third so far
    rules, tabs = {}, []
    for c in news_cols:
        risk = X[c] if EXPECTED[c] == "higher" else -X[c]
        rules[c] = 1 - 0.5 * top_third(risk.dropna())
    for strat in ["WML", "DM2016"]:
        R = pd.DataFrame({f"{strat} static": mon[strat]})
        for c, w in rules.items():
            R[f"{strat}, half when {c} high"] = w * mon[strat]
        for c in rules:
            r = R[[f"{strat} static", f"{strat}, half when {c} high"]].dropna()
            t = r.apply(perf_m).T
            t["rule"], t["share of months cut %"] = c, [0.0, (rules[c].reindex(r.index) < 1).mean() * 100]
            tabs.append(t)
    t3 = pd.concat(tabs)
    t3.to_csv(OUT / "news_position_rules.csv")

    pd.set_option("display.width", 220)
    print("EXPLORATORY: RavenPack news as momentum crash signals (gross returns, frozen results unchanged)\n")
    print("1. AUC for next-month crashes (0.5 = coin flip):"); print(t1.round(3).to_string(index=False), "\n")
    print("2. Walk-forward models:"); print(t2.round(3).to_string(index=False), "\n")
    print("3. Position rules (monthly, no costs):"); print(t3.round(2).to_string())
    print(f"\nWritten to {OUT}")


if __name__ == "__main__":
    run()
