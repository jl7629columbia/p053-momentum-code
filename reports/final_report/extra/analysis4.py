"""Crash-month diagnostics on one definition (review round 3). The crash models are trained on the authors' monthly
WML series (buy-and-hold legs within the month), extended with our construction from January 2024; a crash month is
WML < -10%. This script recomputes the M3 alarm confusion matrix and the signal AUC tables on that definition and
also reports them on daily returns compounded within months, so both readings are documented."""
from pathlib import Path
import numpy as np, pandas as pd, scipy.io as sio
OUT = Path(__file__).resolve().parent; ROOT = Path.home() / "work/proj"
mm = sio.loadmat(ROOT / "data/alldata_lb(12,2).mat")
ref_m = pd.read_excel(ROOT / "data/replication_data.xlsx", sheet_name="monthly", usecols=["Time"])
mon = pd.Series(mm["WML"].ravel(), index=pd.DatetimeIndex(ref_m["Time"]).to_period("M"))
a_m = pd.read_csv(ROOT / "results/A_wml_monthly_12_2.csv", index_col=0, parse_dates=True); a_m.index = a_m.index.to_period("M")
wcol = [c for c in a_m.columns if c.upper() == "WML"][0]
wml_month = pd.concat([mon.loc[:"2023-12"], a_m[wcol].loc["2024-01":]])
b2 = pd.read_csv(ROOT / "results/B2_strategies_daily.csv", index_col=0, parse_dates=True)
wml_comp = (1 + b2.WML_ret).groupby(b2.index.to_period("M")).prod() - 1
DEF = {"monthly": (wml_month < -.10).astype(int), "compounded": (wml_comp < -.10).astype(int)}

def auc(x, y):
    d = pd.DataFrame({"x": x, "y": y}).dropna(); p, n = d.x[d.y == 1], d.x[d.y == 0]
    if len(p) == 0 or len(n) == 0: return np.nan, len(d), int(d.y.sum())
    r = d.x.rank(); a = (r[d.y == 1].sum() - len(p) * (len(p) + 1) / 2) / (len(p) * len(n))
    return a, len(d), len(p)

# signal AUCs, reproducing the original tables on the compounded definition, then on the monthly one
out = []
for f_, ref_f, grp in [("results/news/news_monthly_signals.csv", "results/news/news_auc.csv", None),
                       ("results/new_signals/crsp_macro_monthly_signals.csv", "results/new_signals/auc.csv", "group")]:
    S = pd.read_csv(ROOT / f_, index_col=0); S.index = pd.PeriodIndex(S.index, freq="M")
    ref = pd.read_csv(ROOT / ref_f).set_index("signal")
    for sg, r in ref.iterrows():
        sgn = 1 if r["expected direction"] == "higher" else -1
        row = {"signal": sg, "file": "news" if grp is None else "new_signals", "group": r.get("group", "") if grp else "",
               "reported AUC": r["AUC (expected direction)"], "reported crashes": r["crash months"]}
        for lab, y in DEF.items():
            # restrict to months where the original study had the signal: from its first month through March 2026
            yy = y.loc[pd.Period(r["first month"], "M"):"2026-03"]
            a, n, k = auc(S[sg] * sgn, yy); am, _, _ = auc(S["s2"].where(S[sg].notna()), yy)
            row.update({f"AUC {lab}": a, f"months {lab}": n, f"crashes {lab}": k, f"mkt var AUC {lab}": am})
        out.append(row)
A_ = pd.DataFrame(out).set_index("signal"); A_.to_csv(OUT / "signal_auc_definitions.csv")
pd.set_option("display.width", 250); print(A_.round(3).to_string())

# M3 alarm confusion matrix on both definitions
m3 = pd.read_csv(ROOT / "results/H_m3_monthly_extended.csv"); m3.index = pd.PeriodIndex(m3.period, freq="M")
cm = {}
for lab, y in DEF.items():
    d = pd.DataFrame({"alarm": m3.alarm, "crash": y}).dropna()
    for s_, (a_, z_) in {"1935-2023": ("1935-01", "2023-12"), "2006-2026": ("2006-03", "2026-03")}.items():
        e = d.loc[a_:z_]; tp = int(((e.alarm == 1) & (e.crash == 1)).sum()); fp = int(((e.alarm == 1) & (e.crash == 0)).sum())
        fn = int(((e.alarm == 0) & (e.crash == 1)).sum())
        cm[(lab, s_)] = {"Months": len(e), "Alarm months": tp + fp, "Crash months": tp + fn, "Hits": tp, "False alarms": fp, "Missed crashes": fn,
                         "Precision": tp / max(tp + fp, 1), "Recall": tp / max(tp + fn, 1), "Base rate": (tp + fn) / len(e)}
cm = pd.DataFrame(cm).T; cm.to_csv(OUT / "alarm_confusion_definitions.csv"); print(cm.round(3).to_string())

# DeLong paired tests on the monthly definition, same months, signals as stored (already aligned: known at t-1)
from scipy.stats import norm
def delong(y, a, b):
    y = np.asarray(y).astype(bool); X = np.vstack([a, b]); m, n = y.sum(), (~y).sum()
    V10, V01, aucs = [], [], []
    for x in X:
        pos, neg = x[y], x[~y]
        v10 = np.array([((p > neg).mean() + .5 * (p == neg).mean()) for p in pos]); v01 = np.array([((pos > q).mean() + .5 * (pos == q).mean()) for q in neg])
        aucs.append(v10.mean()); V10.append(v10); V01.append(v01)
    S = np.cov(np.array(V10)) / m + np.cov(np.array(V01)) / n
    d = aucs[0] - aucs[1]; se = np.sqrt(S[0, 0] + S[1, 1] - 2 * S[0, 1]); return aucs[0], aucs[1], d, 2 * norm.sf(abs(d / se))
y = DEF["monthly"]; rows = []
for f_, ref_f, sigs in [("results/news/news_monthly_signals.csv", "results/news/news_auc.csv", ["mkt_neg_share", "mkt_sent", "mkt_sent_chg", "los_sent_chg", "los_minus_win_sent"]),
                        ("results/new_signals/crsp_macro_monthly_signals.csv", "results/new_signals/auc.csv", ["vix", "credit", "lc_loser_share", "vol_losers_end", "rate_chg"])]:
    S = pd.read_csv(ROOT / f_, index_col=0); S.index = pd.PeriodIndex(S.index, freq="M"); ref = pd.read_csv(ROOT / ref_f).set_index("signal")
    for sg in sigs:
        r = ref.loc[sg]; sgn = 1 if r["expected direction"] == "higher" else -1
        d = pd.DataFrame({"x": S[sg] * sgn, "s2": S["s2"], "y": y}).loc[pd.Period(r["first month"], "M"):"2026-03"].dropna()
        a1, a2, dif, pv = delong(d.y.values, d.x.values, d.s2.values)
        rows.append({"signal": sg, "months": len(d), "crashes": int(d.y.sum()), "AUC signal": a1, "AUC market variance": a2, "difference": dif, "DeLong p": pv})
dl = pd.DataFrame(rows).set_index("signal"); dl.to_csv(OUT / "delong.csv"); print(dl.round(3).to_string())
