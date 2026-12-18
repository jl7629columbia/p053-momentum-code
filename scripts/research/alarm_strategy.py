"""Monthly H/M3 alarm with daily (A) or monthly (B) DM2016 and three-factor hedging.

From the project root, after notebooks B, D, E, H and I:
    python scripts/research/alarm_strategy.py
    python scripts/research/alarm_strategy.py --plan B

Inputs are the saved research signals and French factor returns. Outputs are under
results/m3_alarm/ (A) or results/m3_alarm_b/ (B). Three daily net series reproduce Notebook I.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from p053 import strategy_core as sc
from p053.alarm_books import positions, ledger, monthly_book

FACTORS = ["Mkt-RF", "SMB", "HML"]
DAILY_OVERLAY = "M3 timing + hedge"
MONTHLY_OVERLAY = "M3 timing + hedge monthly"


def resort_turnover(calendar, observations):
    """I's two-leg turnover booked at the previous formation close."""
    legs = observations.pivot(index="ym", columns="dec10", values="turnover")[[1, 10]]
    legs.index = pd.PeriodIndex(legs.index, freq="M")
    observed = legs.sum(axis=1, min_count=2).sort_index()
    month_ends = pd.Series(calendar, index=calendar.to_period("M")).groupby(level=0).last()
    next_month = month_ends.index + 1
    amounts = observed.reindex(next_month)
    amounts.loc[next_month < observed.index.min()] = observed.mean()
    # Notebook I books no re-sort after its final observed formation.
    amounts.loc[next_month > observed.index.max()] = 0.
    if amounts.isna().any() or observed.isna().any():
        raise ValueError("Incomplete two-leg turnover within the observed period")
    result = pd.Series(0., index=calendar)
    result.loc[month_ends.to_numpy()] = amounts.to_numpy()
    return result


def run(data, results, output, plan="A"):
    def daily_csv(name, **kwargs):
        return pd.read_csv(results / name, index_col=0, parse_dates=True, **kwargs)

    alarm = pd.read_csv(results / "H_crash_model_monthly.csv", index_col=0)["alarm M3: combined"]
    alarm.index = pd.PeriodIndex(alarm.index, freq="M")
    if not alarm.index.is_unique or not alarm.index.is_monotonic_increasing:
        raise ValueError("M3 forecast months must be unique and sorted")
    # Seed the ledger before evaluation so lagged weights and already-open
    # benchmark positions survive the first evaluation date.
    start = alarm.index[0]
    history = start - 2
    flags = pd.concat([pd.Series(0., index=pd.period_range(history, start - 1, freq="M")), alarm])
    d = daily_csv("D_hedged_wml_daily.csv").loc[str(history):]
    calendar = d.index
    if calendar[-1].to_period("M") != alarm.index[-1]:
        raise ValueError("D and H end in different months")
    b = daily_csv("B2_strategies_daily.csv").reindex(calendar)
    e = daily_csv("E_hedged_timing_weights_daily.csv", header=[0, 1]).reindex(calendar)
    timed = e["hedge_timing", "DM2016"]
    raw = b["w_DM2016_realtime"]
    beta = d[["beta_" + f for f in FACTORS]].set_axis(FACTORS, axis=1)
    factors = sc.load_ff_daily(data).reindex(calendar)[FACTORS]
    np.testing.assert_allclose(d.WML - (beta * factors).sum(axis=1), d.WML_hedged_3f,
                               rtol=0, atol=1e-12)
    inputs = pd.concat([d.WML, raw, timed, beta, factors], axis=1)
    if not np.isfinite(inputs.to_numpy()).all():
        raise ValueError("Incomplete return, timing weight, beta or factor in the study")
    resort = resort_turnover(calendar, pd.read_csv(results / "D_underlying_turnover.csv"))
    ends = ~calendar.to_period("M").duplicated(keep="last")
    one = pd.Series(1., index=calendar)
    zero = one * 0.
    target, gate = positions(timed, flags)
    strategies = {
        "WML 1x": (one, zero), "M3 cash": (1 - gate, zero),
        DAILY_OVERLAY: (target, gate), "Always timing + hedge": (timed, one),
        "DM2016 monthly": (raw.where(ends).ffill(), zero),
    }
    books = {name: ledger(d.WML, factors, beta, wt, hg, resort).loc[str(start):]
             for name, (wt, hg) in strategies.items()}
    overlay = DAILY_OVERLAY
    if plan == "B":
        overlay = MONTHLY_OVERLAY
        books[overlay] = monthly_book(d.WML, factors, beta, timed, flags, resort).loc[str(start):]
    for name, book in books.items():
        if not np.isfinite(book.to_numpy()).all():
            raise ValueError(f"Incomplete ledger for {name}")
    reference = daily_csv("I_net_returns_daily.csv").reindex(books["WML 1x"].index)
    for name, old in [("WML 1x", "WML constant 1x"), ("DM2016 monthly", "DM2016, monthly rebalancing"),
                      ("Always timing + hedge", "DM2016 hedge + timing")]:
        np.testing.assert_allclose(books[name].net, reference[old], atol=2e-12, rtol=0,
                                   err_msg=f"Daily net return mismatch with I for {name}")
    from alarm_reporting import build_reports
    summary, events = build_reports(books, alarm, overlay)
    if plan == "B":
        a_net = books[DAILY_OVERLAY].net
        a_month = (1 + a_net).groupby(a_net.index.to_period("M")).prod() - 1
        events["plan_a_net_pct"] = 100 * events.month.map(a_month)
        events["b_minus_a_pp"] = events.strategy_net_pct - events.plan_a_net_pct
    detail = books[overlay].copy()
    detail.insert(0, "m3_alarm", alarm.loc[detail.index.to_period("M")].to_numpy())
    normal = detail.m3_alarm.eq(0)
    np.testing.assert_array_equal(detail.loc[normal, "held_wml"], np.ones(normal.sum()))
    np.testing.assert_equal(detail.loc[normal, ["held_" + f for f in FACTORS]].to_numpy(), 0.)
    for name, book in books.items():
        if name != overlay:
            detail["net_" + name] = book.net
    output.mkdir(parents=True, exist_ok=True)
    summary.to_csv(output / "summary.csv", index=False)
    events.to_csv(output / "alarm_months.csv", index=False)
    detail.to_csv(output / "daily.csv", index_label="date")
    print(f"{len(detail):,} trading days, {int(alarm.sum())} alarm months, "
          f"three Notebook I daily benchmarks reproduced. Output: {output}")
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.3f}"))


if __name__ == "__main__":
    from p053.paths import DATA, RESULTS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", choices=["A", "B"], default="A")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    folder = "m3_alarm_b" if args.plan == "B" else "m3_alarm"
    run(DATA, RESULTS, args.output or RESULTS / folder, args.plan)
