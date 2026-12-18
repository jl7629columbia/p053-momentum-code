"""Turnover-controlled momentum: trade toward the decile target only when the gain beats a turnover penalty.

Exploratory, follow-up to the December 1 MT review ("something new"). Idea from the IEOR E4576 Week 12 course
code (optimizer_interface_with_turnover.py, momentum_backtest_with_turnover.py), which adds a linear turnover
penalty kappa * sum|w - w0| to portfolio construction instead of charging costs only after the fact.

Each month-end, with w0 the drifted current book and T the target book (d_t x value-weighted WML deciles, where
d_t = 1 for static WML or the monthly DM2016 weight), we solve

    min_x  1/2 * ||x - T||^2 + lam * sum_i |x_i - w0_i|     s.t.  sum_i x_i = 0   (dollar neutral)

This is the course optimizer's objective with alpha = T, Sigma = I and risk aversion 1. It has a closed form:
x_i = w0_i + soft(T_i - w0_i - nu, lam), with nu found by bisection; lam = 0 is full rebalancing. The solution
is checked against the course OSQP optimizer when osqp is installed (--check).

lam is chosen on 2006-2015 (max net Sharpe at 10 bp) and evaluated once on 2016 - Mar 2026.
Monthly, stock level, from the A ledger (applied returns include delisting handling). Borrow and financing
costs are not included; numbers are not comparable one-to-one with notebook I's daily full-cost ledger.

Usage: python scripts/research/turnover_control.py [--check]
Outputs: results/turnover/
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "src"))
from p053.paths import RESULTS  # noqa: E402

OUT = RESULTS / "turnover"
LAMS = [0.0, 1e-4, 2e-4, 5e-4, 1e-3, 2e-3]
COSTS_BP = [10, 20, 30]
DESIGN, EVAL = ("2006-02", "2015-12"), ("2016-01", "2026-03")


def stock_month_returns():
    """Compounded monthly applied returns per stock from the A daily ledger (cached)."""
    path = OUT / "stock_month_returns.parquet"
    if path.exists():
        return pd.read_parquet(path)
    f = pq.ParquetFile(RESULTS / "A_holdings_daily_12_2.parquet")
    parts = []
    for i in range(f.num_row_groups):
        d = f.read_row_group(i, columns=["date", "PERMNO", "applied_return"]).to_pandas()
        d = d.drop_duplicates(["date", "PERMNO"])
        with np.errstate(divide="ignore"):                    # -100% (total loss) -> log of 0
            d["lr"] = np.log1p(d.applied_return.fillna(0.0))
        d["month"] = d.date.dt.to_period("M")
        parts.append(d.groupby(["month", "PERMNO"], as_index=False).lr.sum())
    m = pd.concat(parts).groupby(["month", "PERMNO"], as_index=False).lr.sum()
    m["ret"] = np.expm1(m.pop("lr"))
    m["month"] = m.month.astype(str)
    m.to_parquet(path, index=False)
    return m


def solve(target, w0, lam, iters=100):
    """argmin 1/2||x-T||^2 + lam*||x-w0||_1 s.t. sum x = 0, by bisection on the budget multiplier."""
    if lam == 0:
        return target - target.mean() * 0  # target is already dollar neutral
    d = target - w0
    x = lambda nu: w0 + np.sign(d - nu) * np.maximum(np.abs(d - nu) - lam, 0.0)
    lo, hi = d.min() - lam - 1, d.max() + lam + 1
    for _ in range(iters):
        nu = (lo + hi) / 2
        if x(nu).sum() > 0:
            lo = nu
        else:
            hi = nu
    return x((lo + hi) / 2)


def backtest(targets, rets, scale, lam):
    """Monthly loop. targets[m]: Series of VW WML weights; scale[m]: exposure; rets[m]: Series of stock returns."""
    rows, x0 = [], pd.Series(dtype=float)
    for m in targets:
        T = targets[m] * scale.get(m, np.nan)
        if T.isna().all():
            continue
        r = rets.get(m, pd.Series(dtype=float))
        # names without a return this month left the CRSP universe: hold their drifted value, then exit
        names = T.index.union(x0.index)
        Tv, w0 = T.reindex(names, fill_value=0.0).values, x0.reindex(names, fill_value=0.0).values
        x = pd.Series(solve(Tv, w0, lam), index=names)
        turnover = np.abs(x.values - w0).sum()
        rr = r.reindex(names).fillna(0.0)
        R = float((x * rr).sum())
        x0 = (x * (1 + rr) / (1 + R))
        x0 = x0[(x0.abs() > 1e-10) & names.isin(r.index)]
        rows.append({"month": m, "gross": R, "turnover": turnover, "gross_exposure": x.abs().sum(),
                     "tracking": np.abs(x.values - Tv).sum()})
    return pd.DataFrame(rows).set_index("month")


def stats(b, a, z):
    s = b.loc[a:z]
    out = {"months": len(s), "Sharpe gross": s.gross.mean() / s.gross.std() * np.sqrt(12),
           "turnover x / yr": s.turnover.mean() * 12, "breakeven cost bp": s.gross.mean() / s.turnover.mean() * 1e4}
    for c in COSTS_BP:
        net = s.gross - c / 1e4 * s.turnover
        out[f"Sharpe net {c}bp"] = net.mean() / net.std() * np.sqrt(12)
    net = s.gross - 10 / 1e4 * s.turnover
    w = (1 + net).cumprod()
    out["max DD net 10bp %"] = (w / w.cummax().clip(lower=1) - 1).min() * 100
    out["ann. return net 10bp %"] = net.mean() * 1200
    return out


def check_against_course(targets, course):
    """Compare the closed form with the course OSQP optimizer on one month (needs osqp and the course file)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("opt", course)
    opt = importlib.util.module_from_spec(spec); spec.loader.exec_module(opt)
    m = list(targets)[60]
    T = targets[m].values
    rng = np.random.default_rng(0)
    w0 = T * (1 + rng.normal(0, 0.3, len(T))); w0 -= w0.mean()
    lam = 5e-4
    x_cf = solve(T, w0, lam)
    res = opt._solve_qp(alpha=T, cov=np.eye(len(T)), risk_aversion=1.0, long_only=False, max_position=10.0,
                        gross_leverage=0.0, l1_penalty=0.0, w0=w0, turnover_penalty=lam, max_turnover=None)
    x_qp = res[0] if isinstance(res, tuple) else res
    print(f"Closed form vs course OSQP optimizer, {m}, {len(T)} names: max |difference| = {np.abs(np.asarray(x_qp)[:len(T)] - x_cf).max():.2e}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", metavar="COURSE_FILE", type=Path,
                    help="path to IEOR E4576 Week 12 optimizer_interface_with_turnover.py; compares it with the closed form")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    mr = stock_month_returns()
    rets = {m: g.set_index("PERMNO").ret for m, g in mr.groupby("month")}
    h = pd.read_csv(RESULTS / "A_formation_holdings_12_2.csv", usecols=["month", "PERMNO", "dec10", "formation_cap"])
    h = h[h.dec10.isin([1, 10])]
    targets = {}
    for m, g in h.groupby("month"):
        g = g.groupby(["PERMNO", "dec10"], as_index=False).formation_cap.sum()
        w = g.formation_cap / g.groupby("dec10").formation_cap.transform("sum")
        targets[m] = pd.Series(np.where(g.dec10 == 10, w, -w), index=g.PERMNO.values)
    if args.check:
        check_against_course(targets, args.check)

    b2 = pd.read_csv(RESULTS / "B2_strategies_daily.csv", index_col=0, parse_dates=True, usecols=[0, 15])
    dm = b2.iloc[:, 0].groupby(b2.index.to_period("M")).last().shift(1)          # set at the prior month-end close
    scales = {"WML": {m: 1.0 for m in targets}, "DM2016 monthly": {str(k): v for k, v in dm.items()}}

    rows, series = [], {}
    for sname, sc in scales.items():
        for lam in LAMS:
            b = backtest(targets, rets, sc, lam)
            series[f"{sname} | lam={lam:g}"] = b
            for label, (a, z) in {"design 2006-2015": DESIGN, "evaluation 2016-2026": EVAL, "full 2006-2026": (DESIGN[0], EVAL[1])}.items():
                rows.append({"strategy": sname, "lam": lam, "sample": label, **stats(b, a, z)})
    tab = pd.DataFrame(rows)
    chosen = {s: tab[(tab.strategy == s) & (tab["sample"] == "design 2006-2015")].sort_values("Sharpe net 10bp").lam.iloc[-1]
              for s in scales}
    tab["chosen on design"] = [chosen[s] == l for s, l in zip(tab.strategy, tab.lam)]
    tab.to_csv(OUT / "turnover_control.csv", index=False)
    pd.concat({k: v[["gross", "turnover"]] for k, v in series.items()}, axis=1).to_csv(OUT / "turnover_control_monthly.csv")

    # sanity: full rebalancing should reproduce A's monthly WML
    a = pd.read_csv(RESULTS / "A_deciles_monthly_12_2.csv")
    a10 = a[a.dec10 == 10].set_index("date").mmret - a[a.dec10 == 1].set_index("date").mmret
    a10.index = pd.PeriodIndex(pd.to_datetime(a10.index), freq="M").astype(str)
    g0 = series["WML | lam=0"].gross
    print(f"Correlation of the rebuilt monthly WML (lam=0) with A's monthly WML: {g0.corr(a10.reindex(g0.index)):.4f}\n")
    pd.set_option("display.width", 230)
    cols = ["strategy", "lam", "sample", "Sharpe gross", "Sharpe net 10bp", "Sharpe net 20bp", "Sharpe net 30bp",
            "turnover x / yr", "breakeven cost bp", "max DD net 10bp %", "chosen on design"]
    print(tab[cols].round(3).to_string(index=False))
    print(f"\nChosen lam (design, net 10bp): {chosen}. Written to {OUT}")
