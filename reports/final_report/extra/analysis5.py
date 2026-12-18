"""Round-5 analyses after comparing with other course projects:
(1) managed-minus-static net Sharpe intervals by period, (2) benchmark of our WML against Kenneth French's
momentum deciles, (3) managed WML with a 1x exposure cap, (4) gross-versus-cost split of the managed edge."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import norm
exec(open(Path(__file__).resolve().parent / "analysis.py").read().split("# validation: reproduce")[0])
legs = ns["legs"]; FF_DIR = Path.home() / "ff"     # French data library files, downloaded unmodified

def sr(x): x = x.dropna(); return x.mean() / x.std() * np.sqrt(252)

# (1) block-bootstrap intervals by period: circular 21-day blocks, 2,000 draws, seed 0 (same as analysis.py)
PER = {"1935-2023": ("1935-01-02", "2023-12-29"), "2006-2026": ("2006-03-01", "2026-03-31"),
       "2016-2026": ("2016-01-01", "2026-03-31"), "2024-2026": ("2024-01-01", "2026-03-31")}
rows = {}
for name, (a, z) in PER.items():
    X = pd.DataFrame({"dm": L[DM].net, "base": L[BASE].net, "sel": L[SEL].net}).loc[a:z].dropna()
    Xv = X.values; T = len(Xv); rng = np.random.default_rng(0); B, blk = 2000, 21; srs = []
    for _ in range(B):
        st = rng.integers(0, T, int(np.ceil(T / blk))); idx = ((st[:, None] + np.arange(blk)[None, :]) % T).ravel()[:T]
        s = Xv[idx]; srs.append(s.mean(0) / s.std(0, ddof=1) * np.sqrt(252))
    srs = np.array(srs); pt = Xv.mean(0) / Xv.std(0, ddof=1) * np.sqrt(252)
    for (i, j, lab) in [(0, 1, "Managed WML - static WML"), (2, 1, "Momentum + value - static WML"), (2, 0, "Momentum + value - managed WML")]:
        d = srs[:, i] - srs[:, j]
        rows[(name, lab)] = {"days": T, "point": pt[i] - pt[j], "lo95": np.percentile(d, 2.5), "hi95": np.percentile(d, 97.5),
                             "share_le_0": (d <= 0).mean(), "sr_a": pt[i], "sr_b": pt[j]}
bp = pd.DataFrame(rows).T; bp.index.names = ["period", "comparison"]; bp.to_csv(OUT / "bootstrap_by_period.csv"); print(bp.round(3))

# (2) Kenneth French benchmark: monthly-formed value-weighted deciles (prior 12-2), Hi PRIOR minus Lo PRIOR
def ff_block(path, title):
    lines = path.read_text().splitlines(); s = next(i for i, l in enumerate(lines) if l.strip().startswith(title)) + 1
    rows_ = []
    for l in lines[s + 1:]:
        p = [x.strip() for x in l.split(",")]
        if len(p) < 11 or not p[0].isdigit(): break
        rows_.append(p)
    df = pd.DataFrame(rows_).set_index(0).astype(float) / 100; return df[10] - df[1]
ffm = ff_block(FF_DIR / "10_Portfolios_Prior_12_2.csv", "Value Weight Returns -- Monthly"); ffm.index = pd.PeriodIndex(ffm.index, freq="M")
ours_m = (1 + R).groupby(R.index.to_period("M")).prod() - 1
m = pd.concat({"ours": ours_m, "french": ffm}, axis=1).dropna()
bench = {}
for name, (a, z) in {"1935-2023": ("1935-01", "2023-12"), "2005-2023": ("2005-01", "2023-12"), "2024-2026": ("2024-01", "2026-03"),
                     "1935-2026": ("1935-01", "2026-03")}.items():
    x = m.loc[a:z]
    bench[name] = {"months": len(x), "corr": x.ours.corr(x.french), "mean_ours_pct": 100 * x.ours.mean(), "mean_french_pct": 100 * x.french.mean(),
                   "sharpe_ours": x.ours.mean() / x.ours.std() * np.sqrt(12), "sharpe_french": x.french.mean() / x.french.std() * np.sqrt(12),
                   "worst_ours_pct": 100 * x.ours.min(), "worst_french_pct": 100 * x.french.min(), "te_ann_pct": 100 * (x.ours - x.french).std() * np.sqrt(12)}
bench = pd.DataFrame(bench).T; bench.to_csv(OUT / "french_benchmark.csv"); print(bench.round(3))

# (3) managed WML with a 1x exposure cap, same cost ledger
wdm = w["DM2016 monthly"]
unc = legs(wdm, R, "wml", None); cap = legs(wdm.clip(-1, 1), R, "wml", None)
assert (unc.net - L[DM].net).abs().max() < 1e-12
share_cap = (wdm.loc["1935":"2026-03"].abs() > 1).mean()
lev = {}
for name, (a, z) in PER.items():
    lev[name] = {"uncapped": sr(unc.net.loc[a:z]), "capped_1x": sr(cap.net.loc[a:z]), "static": sr(L[BASE].net.loc[a:z]),
                 "vol_uncapped_pct": 100 * unc.net.loc[a:z].std() * np.sqrt(252), "vol_capped_pct": 100 * cap.net.loc[a:z].std() * np.sqrt(252),
                 "days_above_1x_pct": 100 * (wdm.loc[a:z].abs() > 1).mean()}
lev = pd.DataFrame(lev).T; lev.to_csv(OUT / "leverage_cap.csv"); print(lev.round(3)); print("share of days |w|>1, 1935-2026:", round(share_cap, 3))

# (4) gross versus cost split of the managed edge, 1935-2023
a, z = PER["1935-2023"]
g = {k: sr(L[k].gross.loc[a:z]) for k in [DM, BASE]}; n = {k: sr(L[k].net.loc[a:z]) for k in [DM, BASE]}
split = {"gross_managed": g[DM], "gross_static": g[BASE], "net_managed": n[DM], "net_static": n[BASE],
         "gross_edge": g[DM] - g[BASE], "net_edge": n[DM] - n[BASE]}
json.dump(split, open(OUT / "edge_split.json", "w"), indent=1); print({k: round(v, 3) for k, v in split.items()})
