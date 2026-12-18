"""Cost of the daily leg rebalancing implied by applying daily WML returns to a monthly position (review round 3).
Strategy P&L is c_{t-1} * r_WML,t with c a weight relative to equity. Holding that weight with equal long and short
legs requires trading every day as the legs drift. Two measures of the omitted daily turnover (decided at close t):
  lower bound (dollar neutrality only): c |r_W - r_L| / (1 + g), with r_W - r_L = r_WML;
  full (constant leverage, both legs reset to c of equity): c (|r_W - g| + |r_L - g|) / (1 + g),
where g is the strategy's gross return that day. Winner-only rules: c |r_W - g| / (1 + g).
For the value-momentum candidate the value sleeve's legs are unavailable; its contribution is the neutrality bound
c_v |r_V| / (1 + g) under both measures. Within-leg drift of value-weighted legs needs no trade. Hedge-leg
rebalancing is not included."""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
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
L, CAND, R, daily, vr, vd = ns["L"], ns["CAND"], ns["R"], ns["daily"], ns["value_returns"], ns["value_dates"]
SEL = ns["VALUE_MOMENTUM"]; A, Z = "1935-01-02", "2023-12-29"
rW = daily["WIN"]; rL = rW - R
def sched(mult=1.):
    d = R.index
    return pd.Series(np.select([d < pd.Timestamp("1975-01-01"), d < pd.Timestamp("2000-01-01")], [75., 30.], 10.) * mult, index=d)
SCH = {"10 bp": pd.Series(10., index=R.index), "75/30/10 bp": sched(1.), "150/60/20 bp": sched(2.)}
def sharpe(x): x = x.loc[A:Z].dropna(); return x.mean() / x.std() * np.sqrt(252)
from p053 import strategy_core as sc
src = (OUT / "analysis.py").read_text()
pre = src.split("# validation: reproduce")[0].split("from p053 import strategy_core as sc")[1]
an = dict(ns, np=np, pd=pd, ns=ns); exec("from p053 import strategy_core as sc\n" + pre, an)
sleeve_ledger = an["sleeve_ledger"]

def extra(k, d):
    kind = CAND[k][2]; g = d["gross"]
    if kind == "wml":
        c = d["w"].shift(1).abs()
        lo = c * R.abs() / (1 + g); hi = c * ((rW - g).abs() + (rL - g).abs()) / (1 + g)
    elif kind == "win":
        c = d["w"].shift(1).abs(); lo = hi = c * (rW - g).abs() / (1 + g)
    else:
        c = (.5 * CAND[k][0]).shift(1).reindex(R.index).abs(); v = vr.reindex(R.index).abs()
        lo = c * (R.abs() + v) / (1 + g); hi = c * ((rW - g).abs() + (rL - g).abs() + v) / (1 + g)
    return lo.fillna(0), hi.fillna(0)

rows = {}
for k, d in L.items():
    lo, hi = extra(k, d)
    r = {"Ledger turnover x/yr": d["traded"].loc[A:Z].mean() * 252,
         "Extra x/yr (neutrality)": lo.loc[A:Z].mean() * 252, "Extra x/yr (full)": hi.loc[A:Z].mean() * 252}
    for lab, b in SCH.items():
        if CAND[k][2] == "value_momentum":
            n = sleeve_ledger(.5 * CAND[k][0], .5 * CAND[k][0], bp_series=b).net.reindex(R.index)
        else:
            n = (1 + d.gross) * (1 - b / 1e4 * d.traded) * (1 - d.hedge) - 1 - d.borrow - d.financing
        r[f"SR {lab}"] = sharpe(n)
        r[f"SR {lab} +lo"] = sharpe(n - b / 1e4 * lo)
        r[f"SR {lab} +hi"] = sharpe(n - b / 1e4 * hi)
        r[f"Drag {lab} %/yr (full)"] = (b / 1e4 * hi).loc[A:Z].mean() * 252 * 100
    rows[k] = r
T = pd.DataFrame(rows).T
T.to_csv(OUT / "daily_leg_rebalancing.csv")
pd.set_option("display.width", 300)
print(T.round(2).sort_values("SR 75/30/10 bp", ascending=False).to_string())
