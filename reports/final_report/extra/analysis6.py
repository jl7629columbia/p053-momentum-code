"""Round-6 check: which part of the cost schedule removes the managed-WML edge over 1935-2023.
Adds a schedule that doubles only the pre-1975 cost (150 bp before 1975, 30 bp in 1975-1999, 10 bp from 2000)
to the flat, 75/30/10 and 150/60/20 schedules of analysis.py, same ledger and formulas."""
from pathlib import Path
import numpy as np, pandas as pd
_src = open(Path(__file__).resolve().parent / "analysis.py").read()
exec(_src.split("# validation: reproduce")[0])

def sr(x, a=A, z=Z): x = x.loc[a:z].dropna(); return x.mean() / x.std() * np.sqrt(252)

def schedule(pre75, mid, late):
    d = L[BASE].index
    return pd.Series(np.select([d < pd.Timestamp("1975-01-01"), d < pd.Timestamp("2000-01-01")], [pre75, mid], late), index=d)
SCH = {"10 bp": (10., 10., 10.), "75/30/10 bp": (75., 30., 10.), "150/30/10 bp": (150., 30., 10.), "150/60/20 bp": (150., 60., 20.)}
rows = {}
for k in [DM, SEL, BASE]:
    d = L[k]; row = {}
    for lab, s in SCH.items():
        b = schedule(*s)
        n = sleeve_ledger(.5 * vt, .5 * vt, bp_series=b).net if k == SEL else \
            (1 + d.gross) * (1 - b / 1e4 * d.traded) * (1 - d.hedge) - 1 - d.borrow - d.financing
        row[lab] = sr(n)
    rows[k] = row
T = pd.DataFrame(rows).T
T.loc["Managed WML - static WML"] = T.loc[DM] - T.loc[BASE]
# consistency: the 75/30/10 and 150/60/20 columns must equal analysis.py's output
tv = pd.read_csv(OUT / "time_varying_costs.csv", index_col=0)
assert abs(T.loc[DM, "75/30/10 bp"] - tv.loc[DM, "Historical schedule"]) < 1e-9
assert abs(T.loc[DM, "150/60/20 bp"] - tv.loc[DM, "High schedule (x2 pre-2000)"]) < 1e-9
T.to_csv(OUT / "cost_schedule_split.csv"); print(T.round(3))
