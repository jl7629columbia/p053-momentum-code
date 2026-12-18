"""Additional analyses for the final report revision (risk-matched comparison, static-mix controls,
value-cost boundaries, time-varying costs, bootstrap intervals, deflated Sharpe, alarm diagnostics, mechanism)."""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import norm
OUT = Path(__file__).resolve().parent; ROOT = OUT.parents[2]
if not (ROOT / "notebooks").is_dir(): ROOT = Path.home() / "work/proj"
sys.path.insert(0, str(ROOT / "src"))
nb = json.loads(next((ROOT / "notebooks").glob("09*")).read_text())
ns = {}; old = Path.cwd(); os.chdir(ROOT / "notebooks")
try:
    for c in nb["cells"]:
        if c["cell_type"] != "code": continue
        s = "".join(c["source"])
        if "L = {k: legs(*v)" in s:
            exec(s.split("L = {k: legs(*v)")[0] + "L = {k: legs(*v) for k, v in CAND.items()}\n", ns); break
        exec(s, ns)
finally: os.chdir(old)
from p053 import strategy_core as sc
L, R, vr, vd, uto, vt = ns["L"], ns["R"], ns["value_returns"], ns["value_dates"], ns["uto_both"], ns["value_target"]
w = ns["w"]; BL, BWN = ns["BORROW_LOS"], ns["BORROW_WIN"]
SEL, DM, DD, BASE = "Dynamic half WML + half HML Devil", "DM2016, monthly rebalancing", "DM2016", "WML constant 1x"
A, Z = "1935-01-02", "2023-12-29"

def sleeve_ledger(cw, cv, wml=None, value=None, bp=10., vto=.44, vb=.015, wbl=BL, wbw=BWN, bp_series=None):
    """General two-sleeve ledger; cw, cv are close positions in raw WML and the value factor (decided at close)."""
    wml = R.loc[vd] if wml is None else wml; value = vr.loc[vd] if value is None else value
    cw, cv = cw.reindex(vd), cv.reindex(vd)
    hw, hv = cw.shift(1), cv.shift(1)
    gross = hw * wml.reindex(vd) + hv * value.reindex(vd)
    months = vd.to_period("M"); formation = np.r_[months[:-1] != months[1:], False]
    traded = 2 * cw.diff().abs() + cw.abs() * uto.reindex(vd) + 2 * cv.diff().abs() + cv.abs() * vto * formation
    b = bp if bp_series is None else bp_series.reindex(vd)
    cost = (1 + gross) * b / 1e4 * traded
    fee = sc.borrow_cost(cw, wbl, wbw) + hv.abs() * vb / 252
    return pd.DataFrame({"net": gross - cost - fee, "traded": traded, "gross": gross})

# validation: reproduce the formal candidate exactly
chk = sleeve_ledger(.5 * vt, .5 * vt)
err = (chk.net - L[SEL].net.reindex(vd)).abs().max(); print("reproduce selected candidate, max abs error:", err)
assert err < 1e-12

def monthly(r): return r.resample("ME").apply(lambda x: (1 + x).prod() - 1)
def stats(net, traded=None, a=A, z=Z):
    r = net.loc[a:z].dropna(); m = monthly(r)
    cum = np.log1p(r).cumsum(); mdd = 1 - np.exp(-(cum.cummax() - cum).max())
    ann, vol = r.mean() * 252, r.std() * np.sqrt(252)
    down = r[r < 0].std() * np.sqrt(252) if False else np.sqrt((np.minimum(r, 0) ** 2).mean() * 252)
    q = m.quantile(.05)
    out = {"Sharpe": ann / vol, "Return %": ann * 100, "Vol %": vol * 100, "Max DD %": mdd * 100, "Worst month %": m.min() * 100,
           "Months < -10%": int((m < -.10).sum()), "Skew (monthly)": r.resample("ME").sum().skew(), "Excess kurtosis (monthly)": r.resample("ME").sum().kurt(),
           "CVaR 5% monthly %": m[m <= q].mean() * 100, "Sortino": ann / down, "Calmar": ann / mdd}
    if traded is not None: out["Turnover x/yr"] = traded.loc[a:z].mean() * 252
    return out

ones = pd.Series(1., index=vd); half = pd.Series(.5, index=vd); dmw = w["DM2016 monthly"].reindex(vd)
FOCUS = {
  "Momentum + value (selected; M3-gated 50/50)": (L[SEL].net, L[SEL].traded),
  "Static 50/50 WML + HML Devil (q = 1)": tuple(sleeve_ledger(half, half)[["net", "traded"]].T.values),
  "Alarm-scaled half WML (no value)": (L[SEL].control_net, None),
  "Static half WML (no value)": tuple(sleeve_ledger(half, 0 * half)[["net", "traded"]].T.values),
  "Managed WML + HML Devil, 50/50": tuple(sleeve_ledger(.5 * dmw, half)[["net", "traded"]].T.values),
  "Managed WML (monthly DM2016)": (L[DM].net, L[DM].traded),
  "Daily DM2016": (L[DD].net, L[DD].traded),
  "Static WML": (L[BASE].net, L[BASE].traded)}
FOCUS = {k: (pd.Series(v[0], index=vd) if not isinstance(v[0], pd.Series) else v[0],
             None if v[1] is None else (pd.Series(v[1], index=vd) if not isinstance(v[1], pd.Series) else v[1])) for k, v in FOCUS.items()}
# alarm-scaled half WML turnover: WML sleeve only
FOCUS["Alarm-scaled half WML (no value)"] = (L[SEL].control_net, (2 * (.5 * vt).diff().abs() + (.5 * vt).abs() * uto).reindex(vd))
raw = pd.DataFrame({k: stats(n, t) for k, (n, t) in FOCUS.items()}).T
raw.to_csv(OUT / "controls_raw.csv")
# risk-matched at 10% volatility over 1935-2023 (ex-post constant scaling; diagnostic only)
rm = {}
for k, (n, t) in FOCUS.items():
    v = n.loc[A:Z].std() * np.sqrt(252); kk = .10 / v
    s = stats(n * kk, None if t is None else t * kk); s["Scale factor"] = kk; rm[k] = s
rm = pd.DataFrame(rm).T; rm.to_csv(OUT / "controls_risk_matched.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print(raw.round(3)); print(rm.round(3))

# for all 15 candidates: turnover per unit volatility, breakeven
h = {}
for k, d in L.items():
    r = d.net.loc[A:Z]; vol = r.std() * np.sqrt(252); to = d.traded.loc[A:Z].mean() * 252
    h[k] = {"Sharpe": r.mean() * 252 / vol, "Vol %": vol * 100, "Turnover": to, "Turnover per 10% vol": to / vol * .10}
h = pd.DataFrame(h).T.sort_values("Sharpe", ascending=False); h.to_csv(OUT / "turnover_per_risk.csv"); print(h.round(3))

# value-sleeve cost boundary (1935-2023 and 2006-2026)
grid = []
for vto in [.44, .88, 1.32, 1.76]:
    for vb in [.015, .03, .05, .08]:
        n = sleeve_ledger(.5 * vt, .5 * vt, vto=vto, vb=vb).net
        grid.append({"value turnover / month": vto, "value borrow %": vb * 100,
                     "Sharpe 1935-2023": stats(n)["Sharpe"], "Sharpe 2006-2026": stats(n, a="2006-03-01", z="2026-03-31")["Sharpe"]})
grid = pd.DataFrame(grid); grid.to_csv(OUT / "value_cost_grid.csv"); print(grid.round(3))

# robustness of the selected design
fr = pd.read_csv(ROOT / "data/F-F_Research_Data_Factors_daily.csv", skiprows=4, index_col=0)
fr = fr[fr.index.astype(str).str.strip().str.match(r"^\d{8}$")]; fr.index = pd.to_datetime(fr.index.astype(str).str.strip(), format="%Y%m%d"); fr = fr.astype(float) / 100
hml = fr["HML"].reindex(vd)
rob = {}
for lab, cw, cv, kw in [("Baseline: 50/50, M3-gated, HML Devil", .5 * vt, .5 * vt, {}),
                        ("Momentum share 25%", .25 * vt, .75 * vt, {}), ("Momentum share 75%", .75 * vt, .25 * vt, {}),
                        ("Fama-French HML instead of HML Devil", .5 * vt, .5 * vt, {"value": hml}),
                        ("Value costs doubled (0.88 turnover, 3% borrow)", .5 * vt, .5 * vt, {"vto": .88, "vb": .03}),
                        ("No gating (q = 1)", half, half, {})]:
    n = sleeve_ledger(cw, cv, **kw).net
    s1, s2 = stats(n), stats(n, a="2006-03-01", z="2026-03-31")
    rob[lab] = {"Sharpe 1935-2023": s1["Sharpe"], "Vol %": s1["Vol %"], "Max DD %": s1["Max DD %"], "Months < -10%": s1["Months < -10%"], "Sharpe 2006-2026": s2["Sharpe"]}
rob = pd.DataFrame(rob).T; rob.to_csv(OUT / "selected_robustness.csv"); print(rob.round(3))

# time-varying trading-cost schedule (stylized, informed by Jones 2002)
def sched(mult=1.):
    d = L[BASE].index
    return pd.Series(np.select([d < pd.Timestamp("1975-01-01"), d < pd.Timestamp("2000-01-01")], [75., 30.], 10.) * mult, index=d)
tv = {}
for k, d in L.items():
    row = {"Base 10 bp": stats(d.net)["Sharpe"]}
    for lab, m in [("Historical schedule", 1.), ("High schedule (x2 pre-2000)", 2.)]:
        b = sched(m)
        if m == 2.: b = b.where(b.index >= pd.Timestamp("2000-01-01"), b * 1)  # already doubled
        if k == SEL:
            n = sleeve_ledger(.5 * vt, .5 * vt, bp_series=b).net
        else:
            n = (1 + d.gross) * (1 - b / 1e4 * d.traded) * (1 - d.hedge) - 1 - d.borrow - d.financing
        row[lab] = stats(n)["Sharpe"]
    tv[k] = row
tv = pd.DataFrame(tv).T.sort_values("Historical schedule", ascending=False); tv.to_csv(OUT / "time_varying_costs.csv"); print(tv.round(3))

# block-bootstrap Sharpe intervals and differences (circular, 21-day, 2,000 draws, seed 0)
X = pd.DataFrame({"sel": L[SEL].net, "dm": L[DM].net, "dd": L[DD].net, "base": L[BASE].net,
                  "mix": FOCUS["Static 50/50 WML + HML Devil (q = 1)"][0], "half": L[SEL].control_net}).loc[A:Z].dropna()
Xv = X.values; T = len(Xv); rng = np.random.default_rng(0); B = 2000; blk = 21
srs = []
for b in range(B):
    starts = rng.integers(0, T, int(np.ceil(T / blk)))
    idx = ((starts[:, None] + np.arange(blk)[None, :]) % T).ravel()[:T]
    s = Xv[idx]; srs.append(s.mean(0) / s.std(0, ddof=1) * np.sqrt(252))
srs = np.array(srs); point = Xv.mean(0) / Xv.std(0, ddof=1) * np.sqrt(252); cols = list(X.columns)
ci = {}
for i, c in enumerate(cols): ci[c] = (point[i], *np.percentile(srs[:, i], [2.5, 97.5]))
for a_, b_ in [("sel", "dd"), ("sel", "dm"), ("sel", "mix"), ("sel", "half"), ("dm", "base"), ("mix", "base")]:
    i, j = cols.index(a_), cols.index(b_); d = srs[:, i] - srs[:, j]
    ci[f"{a_} - {b_}"] = (point[i] - point[j], *np.percentile(d, [2.5, 97.5]))
ci = pd.DataFrame(ci, index=["point", "lo95", "hi95"]).T; ci.to_csv(OUT / "bootstrap_ci.csv"); print(ci.round(3))
i, j = cols.index("dm"), cols.index("base"); d = srs[:, i] - srs[:, j]
z = (point[i] - point[j]) / d.std(ddof=1); json.dump({"diff": float(point[i] - point[j]), "boot_se": float(d.std(ddof=1)), "z": float(z),
    "p_one_sided_normal": float(norm.sf(z)), "share_draws_le_0": float((d <= 0).mean()), "bonferroni_100_threshold": 0.05 / 100}, open(OUT / "dm_vs_static.json", "w"))
print("dm-static z", z, norm.sf(z), (d <= 0).mean())

# deflated Sharpe ratio (Bailey and Lopez de Prado 2014), daily units
daily_sr = {k: d.net.loc[A:Z].mean() / d.net.loc[A:Z].std() for k, d in L.items()}
V = np.var(list(daily_sr.values()), ddof=1); g = 0.5772156649
def dsr(k, N):
    r = L[k].net.loc[A:Z].dropna(); sr = r.mean() / r.std(); sk, ku = r.skew(), r.kurt() + 3
    sr0 = np.sqrt(V) * ((1 - g) * norm.ppf(1 - 1 / N) + g * norm.ppf(1 - 1 / (N * np.e)))
    return norm.cdf((sr - sr0) * np.sqrt(len(r) - 1) / np.sqrt(1 - sk * sr + (ku - 1) / 4 * sr ** 2))
ds = pd.DataFrame({k: {f"N={N}": dsr(k, N) for N in [15, 50, 100]} for k in [SEL, DM, DD, "BS2015", BASE]}).T
ds.to_csv(OUT / "deflated_sharpe.csv"); print(ds.round(4))

# M3 alarm diagnostics vs WML crash months (monthly compounded WML, < -10%)
m3 = pd.read_csv(ROOT / "results/H_m3_monthly_extended.csv"); m3.index = pd.PeriodIndex(m3.period, freq="M")
wm = monthly(R.loc["1935":"2023"]); wm.index = wm.index.to_period("M")
dfa = pd.DataFrame({"alarm": m3.alarm, "crash": (wm < -.10).astype(int)}).dropna()
cm = {}
for lab, a_, z_ in [("1935-2023", "1935-01", "2023-12"), ("1950-2023", "1950-01", "2023-12")]:
    d = dfa.loc[a_:z_]; tp = int(((d.alarm == 1) & (d.crash == 1)).sum()); fp = int(((d.alarm == 1) & (d.crash == 0)).sum())
    fn = int(((d.alarm == 0) & (d.crash == 1)).sum()); tn = int(((d.alarm == 0) & (d.crash == 0)).sum())
    cm[lab] = {"Months": len(d), "Alarm months": tp + fp, "Crash months": tp + fn, "Hits": tp, "False alarms": fp, "Missed crashes": fn,
               "Precision": tp / (tp + fp), "Recall": tp / (tp + fn), "Base rate": (tp + fn) / len(d)}
cm = pd.DataFrame(cm).T; cm.to_csv(OUT / "alarm_confusion.csv"); print(cm.round(3))

# mechanism: value vs momentum by market state (monthly)
mk = monthly((fr["Mkt-RF"] + fr["RF"]).loc["1927":"2026-03"]); mk.index = mk.index.to_period("M")
bear = (np.expm1(np.log1p(mk).rolling(24).sum().shift(1)) < 0)
hv = monthly(vr.dropna().loc["1935":"2026-03"]); hv.index = hv.index.to_period("M")
wm2 = monthly(R.loc["1935":"2026-03"]); wm2.index = wm2.index.to_period("M")
M = pd.DataFrame({"WML": wm2, "HML Devil": hv, "Mkt": mk, "bear": bear}).dropna()
mech = {}
for lab, mask in [("All months", M.index == M.index), ("Bull markets", ~M.bear), ("Bear markets", M.bear),
                  ("Bear-market rebounds (market up)", M.bear & (M.Mkt > 0)), ("Bear markets, market down", M.bear & (M.Mkt <= 0))]:
    d = M[mask]; mech[lab] = {"Months": len(d), "Corr(WML, HML Devil)": d.WML.corr(d["HML Devil"]),
                             "Mean WML %": d.WML.mean() * 100, "Mean HML Devil %": d["HML Devil"].mean() * 100}
mech = pd.DataFrame(mech).T; mech.to_csv(OUT / "mechanism_states.csv"); print(mech.round(3))
worst = M.WML.nsmallest(10); wt = pd.DataFrame({"WML %": worst * 100, "HML Devil %": M.loc[worst.index, "HML Devil"] * 100})
wt.to_csv(OUT / "mechanism_worst10.csv"); print(wt.round(1))
reb = {"WML %": ((1 + R.loc["2009-03-09":"2009-09-30"]).prod() - 1) * 100, "HML Devil %": ((1 + vr.loc["2009-03-09":"2009-09-30"]).prod() - 1) * 100}
print("2009 rebound", reb); json.dump(reb, open(OUT / "rebound2009.json", "w"))
# exposure spike
dmm = w["DM2016 monthly"].loc["2000":]; print("max monthly DM exposure since 2000:", dmm.idxmax(), dmm.max())
dmd = w["DM2016"].loc["2000":]; print("max daily DM exposure since 2000:", dmd.idxmax(), dmd.max())
print(w["DM2016 monthly"].loc["2009-03":"2009-10"].resample("ME").last().round(2))
