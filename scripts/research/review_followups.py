"""Follow-up checks requested at the December 1, 2026 MT review (exploratory; frozen main results unchanged).

1. Execution lag: the realized ledger assumes a weight set at the close of day t-1 earns day t's return.
   The MT noted that a signal computed from day t-1's close cannot be traded until day t, so the position
   first earns on day t+1. We delay every position-dependent ledger item by one extra trading day.
2. Quintiles vs. deciles: long-short built from the top and bottom 20% (quintiles) instead of 10%.
3. Skew-t fix look-back: the standardization window of the selected skew-t fix (5 years) vs. 1, 2 and 3 years.

Outputs are written to results/mt_followups/.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "src"))
from p053.paths import RESULTS  # noqa: E402

OUT = RESULTS / "mt_followups"
OUT.mkdir(parents=True, exist_ok=True)
SAMPLES = [("1935", "2023", "1935-2023"), ("2006-03", "2026-03", "2006-2026"), ("2024", "2026-03", "2024-2026")]


def sharpe(r, ann=252):
    r = r.dropna()
    return r.mean() / r.std(ddof=1) * np.sqrt(ann)


def max_drawdown(r):
    w = (1 + r.dropna()).cumprod()
    return (w / w.cummax().clip(lower=1) - 1).min()


# ------------------------------------------------------------------ 1. execution lag
def execution_lag(fee=10):
    ledger_path = PROJECT / "app" / "data" / "ledger.parquet"
    panel = pd.read_parquet(ledger_path)
    panel["date"] = pd.to_datetime(panel["date"])
    wml = pd.read_csv(RESULTS / "B2_strategies_daily.csv", index_col=0, parse_dates=True)["WML_ret"]
    rows = []
    for name, g in panel.groupby("strategy"):
        g = g.set_index("date").sort_index()
        # Only rules whose gross return is exactly position x WML can be re-lagged this way.
        if (g["gross"] - g["w"].shift(1) * wml.reindex(g.index)).abs().max() > 1e-12:
            continue
        base = g["net"]
        gross = g["w"].shift(2) * wml.reindex(g.index)
        lagged = ((1 + gross) * (1 - fee / 1e4 * g["traded"].shift(1)) * (1 - g["hedge"].shift(1))
                  - 1 - g["borrow"].shift(1) - g["financing"].shift(1))
        for a, z, label in SAMPLES:
            b, l = base.loc[a:z], lagged.loc[a:z]
            rows.append({"strategy": name, "sample": label, "net Sharpe, base": sharpe(b), "net Sharpe, +1 day": sharpe(l),
                         "change": sharpe(l) - sharpe(b), "max DD, base %": max_drawdown(b) * 100,
                         "max DD, +1 day %": max_drawdown(l) * 100})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "execution_lag.csv", index=False)
    return out


# ------------------------------------------------------------------ 2. quintiles vs deciles
def quintiles():
    m = pd.read_csv(RESULTS / "A_deciles_monthly_12_2.csv", parse_dates=["date"])
    def leg(deciles):
        x = m[m.dec10.isin(deciles)]
        return x.groupby("date").apply(lambda d: np.average(d.mmret, weights=d.totme), include_groups=False)
    wml10 = leg([10]) - leg([1])
    wml5 = leg([9, 10]) - leg([1, 2])
    stocks10 = m[m.dec10.isin([1, 10])].groupby("date").qsize.sum().mean()
    stocks5 = m[m.dec10.isin([1, 2, 9, 10])].groupby("date").qsize.sum().mean()
    rows = []
    for name, r, n in [("Deciles (top 10% - bottom 10%)", wml10, stocks10), ("Quintiles (top 20% - bottom 20%)", wml5, stocks5)]:
        rows.append({"construction": name, "months": len(r), "avg. stocks in the two legs": round(n),
                     "annual mean %": r.mean() * 1200, "annual vol %": r.std() * np.sqrt(12) * 100,
                     "Sharpe": sharpe(r, 12), "max DD %": max_drawdown(r) * 100, "worst month %": r.min() * 100,
                     "months below -10%": int((r < -0.10).sum()), "correlation with deciles": r.corr(wml10)})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "quintiles_vs_deciles.csv", index=False)
    pd.DataFrame({"deciles": wml10, "quintiles": wml5}).to_csv(OUT / "quintile_decile_monthly.csv")
    return out


# ------------------------------------------------------------------ 3. skew-t look-back
def skewt_lookback(years=(1, 2, 3, 5)):
    path = PROJECT / "scripts" / "research" / "skewt_repair" / "D_skewt_fixes.py"
    spec = importlib.util.spec_from_file_location("skt_fix", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    df = mod.load()
    original = mod.zscore
    rows = []
    for y in years:
        mod.zscore = lambda s, window=252 * y: original(s, window)
        w = mod.build_positions(df)
        r = w.shift(1).mul(df["WML_ret"], axis=0)
        for col in ["risk z-score | signed", "risk z-score", "DM2016 (benchmark)"]:
            row = {"look-back (years)": y, "variant": col}
            for a, z, label in [("1935", "2009", "design 1935-2009"), ("2010", "2023", "validation 2010-2023"),
                                ("2024", "2026-03", "recent 2024-2026")]:
                row["Sharpe, " + label] = sharpe(r[col].loc[a:z])
            rows.append(row)
    mod.zscore = original
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "skewt_lookback.csv", index=False)
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    print("EXPLORATORY follow-ups to the MT review; frozen main results unchanged.\n")
    print(execution_lag().round(3).to_string(index=False), "\n")
    print(quintiles().round(3).to_string(index=False), "\n")
    print(skewt_lookback().round(3).to_string(index=False))
