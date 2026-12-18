"""Second-round revision analyses: monthly vs daily WML definitions, HML Devil checks, DeLong tests,
market-variance gate, execution delay inside notebook I's ledger, capacity-adjusted returns."""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd, scipy.io as sio
from scipy.stats import norm
OUT = Path(__file__).resolve().parent; ROOT = OUT.parents[2]
if not (ROOT / "notebooks").is_dir(): ROOT = Path.home() / "work/proj"
sys.path.insert(0, str(ROOT / "src"))
nb = json.loads(next((ROOT / "notebooks").glob("09*")).read_text()); ns = {}; old = Path.cwd(); os.chdir(ROOT / "notebooks")
try:
    for c in nb["cells"]:
        if c["cell_type"] != "code": continue
        s = "".join(c["source"])
        if "L = {k: legs(*v)" in s:
            exec(s.split("L = {k: legs(*v)")[0] + "L = {k: legs(*v) for k, v in CAND.items()}\n", ns); break
        exec(s, ns)
finally: os.chdir(old)
L, R, vr, vd, uto, vt, w, wh = ns["L"], ns["R"], ns["value_returns"], ns["value_dates"], ns["uto_both"], ns["value_target"], ns["w"], ns["wh"]
SEL, DM, DD, BASE = "Dynamic half WML + half HML Devil", "DM2016, monthly rebalancing", "DM2016", "WML constant 1x"
A, Z = "1935-01-02", "2023-12-29"
res = {}
def sr(x): x = x.dropna(); return x.mean() / x.std() * np.sqrt(252)

# 1. monthly author series vs compounded daily series (January 2001 and crash counts)
mm = sio.loadmat(ROOT / "data/alldata_lb(12,2).mat"); md = sio.loadmat(ROOT / "data/alldata_lb(12,2)_d.mat")
ref_m = pd.read_excel(ROOT / "data/replication_data.xlsx", sheet_name="monthly", usecols=["Time"])
mon = pd.DataFrame({k: mm[k].ravel() for k in ["WIN", "LOS", "WML"]}, index=pd.DatetimeIndex(ref_m["Time"]).to_period("M"))
Y = md["Y"].ravel() if md["Y"].size == md["WML"].size else None
dd_ = pd.DataFrame({k: md[k].ravel() for k in ["WIN", "LOS", "WML"]})
dd_.index = pd.to_datetime(pd.Series(Y).astype(int).astype(str), format="%Y%m%d") if Y is not None else R.loc[:"2023"].index[-len(dd_):]
jan = dd_.loc["2001-01"]
res["jan2001"] = {"monthly series WML": float(mon.loc["2001-01", "WML"]), "monthly WIN": float(mon.loc["2001-01", "WIN"]), "monthly LOS": float(mon.loc["2001-01", "LOS"]),
                  "compounded daily WML": float((1 + jan.WML).prod() - 1), "compounded daily WIN": float((1 + jan.WIN).prod() - 1),
                  "compounded daily LOS": float((1 + jan.LOS).prod() - 1), "WIN minus LOS, each compounded": float((1 + jan.WIN).prod() - (1 + jan.LOS).prod())}
dm_ = dd_.groupby(dd_.index.to_period("M")).apply(lambda g: pd.Series({"daily_comp": (1 + g.WML).prod() - 1, "legs": (1 + g.WIN).prod() - (1 + g.LOS).prod()}))
cmp_ = mon.join(dm_, how="inner").loc["1935-01":"2023-12"]
res["crash_counts_1935_2023"] = {"monthly series": int((cmp_.WML < -.1).sum()), "daily compounded": int((cmp_.daily_comp < -.1).sum()), "legs compounded": int((cmp_.legs < -.1).sum()),
                                 "corr monthly vs daily_comp": float(cmp_.WML.corr(cmp_.daily_comp)), "corr monthly vs legs": float(cmp_.WML.corr(cmp_.legs))}
print(json.dumps(res, indent=1))

# 2. HML Devil vs Fama-French HML
fr = pd.read_csv(ROOT / "data/F-F_Research_Data_Factors_daily.csv", skiprows=4, index_col=0)
fr = fr[fr.index.astype(str).str.strip().str.match(r"^\d{8}$")]; fr.index = pd.to_datetime(fr.index.astype(str).str.strip(), format="%Y%m%d"); fr = fr.astype(float) / 100
hv = vr.dropna(); hm = fr["HML"]
mo = lambda x: x.resample("ME").apply(lambda g: (1 + g).prod() - 1)
H = pd.DataFrame({"HML Devil": mo(hv.loc["1935":"2026-03"]), "FF HML": mo(hm.loc["1935":"2026-03"])}).dropna()
res["hml_check"] = {"corr monthly": float(H.corr().iloc[0, 1]), "Apr 2009 Devil": float(H.loc["2009-04", "HML Devil"].iloc[0]), "Apr 2009 FF": float(H.loc["2009-04", "FF HML"].iloc[0]),
                    "Sep 1939 Devil": float(H.loc["1939-09", "HML Devil"].iloc[0]), "Sep 1939 FF": float(H.loc["1939-09", "FF HML"].iloc[0]),
                    "Mar9-Sep30 2009 Devil": float((1 + hv.loc["2009-03-09":"2009-09-30"]).prod() - 1), "Mar9-Sep30 2009 FF": float((1 + hm.loc["2009-03-09":"2009-09-30"]).prod() - 1),
                    "max month Devil": float(H["HML Devil"].max()), "max month FF": float(H["FF HML"].max())}
print(json.dumps(res["hml_check"], indent=1))

# 3. DeLong paired AUC tests on the same months (signal vs market variance)
def delong(y, a, b):
    y = np.asarray(y).astype(bool); X = np.vstack([a, b]); m, n = y.sum(), (~y).sum()
    def V(x):
        pos, neg = x[y], x[~y]
        v10 = np.array([((p > neg).mean() + .5 * (p == neg).mean()) for p in pos]); v01 = np.array([((pos > q).mean() + .5 * (pos == q).mean()) for q in neg])
        return v10, v01
    aucs, V10, V01 = [], [], []
    for x in X: v10, v01 = V(x); aucs.append(v10.mean()); V10.append(v10); V01.append(v01)
    S10, S01 = np.cov(np.array(V10)), np.cov(np.array(V01)); S = S10 / m + S01 / n
    d = aucs[0] - aucs[1]; se = np.sqrt(S[0, 0] + S[1, 1] - 2 * S[0, 1]); return aucs[0], aucs[1], d, 2 * norm.sf(abs(d / se))
a_m = pd.read_csv(ROOT / "results/A_wml_monthly_12_2.csv", index_col=0, parse_dates=True); a_m.index = a_m.index.to_period("M")
wcol = [c for c in a_m.columns if c.upper() == "WML"][0]
wml_m = pd.concat([mon.WML.loc[:"2023-12"], a_m[wcol].loc["2024-01":]]); crash = (wml_m < -.10).astype(int)
ref = {s_: r_ for s_, r_ in pd.read_csv(ROOT / "results/news/news_auc.csv").set_index("signal").iterrows()}
ref.update({s_: r_ for s_, r_ in pd.read_csv(ROOT / "results/new_signals/auc.csv").set_index("signal").iterrows()})
out = []
for f_, sigs in [("results/news/news_monthly_signals.csv", ["mkt_neg_share", "mkt_sent", "mkt_sent_chg", "los_sent_chg", "los_minus_win_sent"]),
                 ("results/new_signals/crsp_macro_monthly_signals.csv", ["vix", "credit", "lc_loser_share", "vol_losers_end", "rate_chg"])]:
    S_ = pd.read_csv(ROOT / f_, index_col=0); S_.index = pd.PeriodIndex(S_.index, freq="M")
    for sg in sigs:
        direction = 1 if ref[sg]["expected direction"] == "higher" else -1
        best = None
        for lag in [0, 1]:
            d = pd.DataFrame({"x": S_[sg].shift(lag) * direction, "s2": S_["s2"].shift(lag), "y": crash}).dropna()
            if len(d) < 50 or d.y.sum() < 5: continue
            a1, a2, dif, pv = delong(d.y.values, d.x.values, d.s2.values)
            gap = abs(a1 - ref[sg]["AUC (expected direction)"])
            if best is None or gap < best[0]: best = (gap, lag, a1, a2, dif, pv, len(d), int(d.y.sum()))
        out.append({"signal": sg, "lag used": best[1], "AUC signal": best[2], "AUC market variance": best[3], "difference": best[4], "DeLong p": best[5], "months": best[6], "crashes": best[7], "gap to reported AUC": best[0]})
dl = pd.DataFrame(out).set_index("signal"); dl.to_csv(OUT / "delong_round3_superseded.csv"); print(dl.round(3))  # superseded by analysis4.py (signals as stored, no extra lag)

# 4. market-variance gate: alarm when month-end 126-day market variance exceeds the 90th percentile of its expanding history
daily = ns["daily"]; per = daily.index.to_period("M")
s2m = ((daily["mkt"] + daily["rfr"]).rolling(126).var() * 252).groupby(per).last()
thr = s2m.expanding(60).quantile(.90)
flag_next = (s2m > thr).astype(int).shift(1)  # flag for month t uses information at the end of t-1
m3 = pd.read_csv(ROOT / "results/H_m3_monthly_extended.csv", index_col="period")["alarm"]; m3.index = pd.PeriodIndex(m3.index, freq="M")
flags = flag_next.reindex(m3.index).fillna(0).astype(int)
seed = pd.Period(ns["SEL"][0], freq="M") - 1
tgt, _ = ns["monthly_positions"](wh.loc[vd, "DM2016"], pd.concat([pd.Series(0, index=[seed]), flags]))
tgt = tgt.reindex(R.index)
from p053.value_momentum import value_momentum_ledger
s2g = value_momentum_ledger(R.loc[vd], vr.loc[vd], tgt.loc[vd], uto.loc[vd], stock_bp=10., loser_borrow=ns["BORROW_LOS"], winner_borrow=ns["BORROW_WIN"])
chk = value_momentum_ledger(R.loc[vd], vr.loc[vd], vt.loc[vd], uto.loc[vd], stock_bp=10., loser_borrow=ns["BORROW_LOS"], winner_borrow=ns["BORROW_WIN"])
assert (chk.net - L[SEL].net.loc[vd]).abs().max() < 1e-12
mix = value_momentum_ledger(R.loc[vd], vr.loc[vd], pd.Series(1., index=vd), uto.loc[vd], stock_bp=10., loser_borrow=ns["BORROW_LOS"], winner_borrow=ns["BORROW_WIN"])
G = pd.DataFrame({"m3": L[SEL].net.loc[vd], "s2": s2g.net, "none": mix.net}).loc[A:Z].dropna()
gate = {"alarm months 1935-2023 (M3)": int(m3.loc["1935-01":"2023-12"].sum()), "alarm months 1935-2023 (variance)": int(flags.loc["1935-01":"2023-12"].sum()),
        "overlap": int(((m3 == 1) & (flags == 1)).loc["1935-01":"2023-12"].sum())}
Xv = G.values; T = len(Xv); rng = np.random.default_rng(0); srs = []
for b in range(2000):
    st_ = rng.integers(0, T, int(np.ceil(T / 21))); idx = ((st_[:, None] + np.arange(21)[None, :]) % T).ravel()[:T]
    s_ = Xv[idx]; srs.append(s_.mean(0) / s_.std(0, ddof=1) * np.sqrt(252))
srs = np.array(srs); pt = Xv.mean(0) / Xv.std(0, ddof=1) * np.sqrt(252)
for k_, (i_, j_) in {"M3 gate": (0, None), "Variance gate": (1, None), "No gate": (2, None), "M3 - variance gate": (0, 1), "Variance gate - no gate": (1, 2)}.items():
    if j_ is None: gate[k_] = [float(pt[i_]), *np.percentile(srs[:, i_], [2.5, 97.5]).tolist()]
    else: gate[k_] = [float(pt[i_] - pt[j_]), *np.percentile(srs[:, i_] - srs[:, j_], [2.5, 97.5]).tolist()]
for k_, n_ in [("variance gate 2006-2026", s2g.net), ("M3 gate 2006-2026", L[SEL].net)]:
    gate[k_] = sr(n_.loc["2006-03-01":"2026-03-31"])
gate["variance gate vol %"] = float(G.s2.std() * np.sqrt(252) * 100)
json.dump(gate, open(OUT / "variance_gate.json", "w"), indent=1); print(json.dumps(gate, indent=1))

# 5. one extra day of execution delay inside notebook I's ledger
lag = []
for name in [DM, DD, "BS2015", BASE, "skt: mu+risk"]:
    wt, r_, kind, B = ns["CAND"][name]
    base = ns["legs"](wt, r_, kind, B).net; late = ns["legs"](wt.shift(1), r_, kind, B).net
    for lab, a_, z_ in [("1935-2023", A, Z), ("2006-2026", "2006-03-01", "2026-03-31"), ("2024-2026", "2024-01-01", "2026-03-31")]:
        lag.append({"strategy": name, "sample": lab, "base": sr(base.loc[a_:z_]), "plus one day": sr(late.loc[a_:z_])})
late_v = value_momentum_ledger(R.loc[vd], vr.loc[vd], vt.shift(1).loc[vd].fillna(0), uto.loc[vd], stock_bp=10., loser_borrow=ns["BORROW_LOS"], winner_borrow=ns["BORROW_WIN"]).net
for lab, a_, z_ in [("1935-2023", A, Z), ("2006-2026", "2006-03-01", "2026-03-31"), ("2024-2026", "2024-01-01", "2026-03-31")]:
    lag.append({"strategy": SEL, "sample": lab, "base": sr(L[SEL].net.loc[a_:z_]), "plus one day": sr(late_v.loc[a_:z_])})
lag = pd.DataFrame(lag); lag["change"] = lag["plus one day"] - lag["base"]; lag.to_csv(OUT / "execution_lag_current.csv", index=False); print(lag.round(3))

# 6. approximate net Sharpe of managed WML after modelled impact, by fund size (5-day execution, 10% ADV, eta 0.5), 2006-2026
k = pd.read_csv(ROOT / "app/data/K_execution_cost_sensitivity.csv") if (ROOT / "app/data/K_execution_cost_sensitivity.csv").is_file() else None
k = k[(k.period == "2006-2026") & (k.participation_limit.round(3) == .1) & (k.impact_coefficient == .5)]
n = L[DM].net.loc["2006-03-01":"2026-03-31"]; ann, vol = n.mean() * 252, n.std() * np.sqrt(252)
cap = []
for (aum, days), g in k.groupby(["aum_M", "execution_days"]):
    imp = g.annual_temporary_impact_bps_AUM_priced.iloc[0] / 1e4
    cap.append({"AUM $M": aum, "days": days, "impact bp": imp * 1e4, "net return %": (ann - imp) * 100, "approx net Sharpe": (ann - imp) / vol,
                "share executable %": g.complete_orders_within_limit_pct.iloc[0]})
cap = pd.DataFrame(cap); cap.to_csv(OUT / "capacity_curve.csv", index=False); print(cap.round(3)); print("base net", ann, vol, ann / vol)
# extension facts
e = L[SEL].net.loc["2024-01-01":"2026-03-31"]
print("extension vol", e.std() * np.sqrt(252), "alarms 2024-26", int(m3.loc["2024-01":"2026-03"].sum()))
json.dump(res, open(OUT / "series_checks.json", "w"), indent=1, default=float)
