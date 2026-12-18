"""Common-date performance and calendar-month attribution for the M3 overlay."""

import math

import numpy as np
import pandas as pd


_BASELINE = "WML 1x"
_CASH = "M3 cash"
_CONDITIONAL = "M3 timing + hedge"
_STRATEGIES = (_BASELINE, _CASH, _CONDITIONAL, "Always timing + hedge", "DM2016 monthly")
_WINDOWS = (
    ("historical", "1950-01-01", "2024-01-01"),
    ("measured_turnover", "2006-03-01", "2024-01-01"),
    ("recent", "2024-01-01", None),
)
_DAYS_PER_YEAR = 252
_CRASH_THRESHOLD = -0.10
_COSTS = ["stock_cost", "hedge_cost", "borrow_cost"]
_EFFECTS = {
    "wml_pnl": "timing_pp",
    "hedge_pnl": "hedge_pp",
    "stock_cost": "incremental_stock_cost_pp",
    "hedge_cost": "incremental_hedge_cost_pp",
    "borrow_cost": "incremental_borrow_cost_pp",
}
_ALARM_COLUMNS = [
    "month", "n_days", "wml_net_pct", "strategy_net_pct", "m3_cash_net_pct",
    *_EFFECTS.values(), "incremental_costs_pp", "total_pp",
]
_SUMMARY_METHOD = (
    "All strategies use the same holding dates. Returns and cost drag annualize "
    "daily arithmetic means at 252 trading days. Volatility and Sharpe use sample "
    "daily standard deviation and sqrt(252). Sharpe uses the ledger return mean "
    "directly and is undefined at zero volatility or with fewer than two days. "
    "Drawdown starts from wealth 1. Worst month and crash counts use compounded "
    "net returns by holding month. A crash month is strictly below -10%. "
    "Turnover is annualized from the supplied daily values in multiples of "
    "capital. The measured-turnover window begins in March 2006."
)
_ALARM_METHOD = (
    "Calendar-month attribution uses realized holding days. Prior-close entry "
    "may occur outside the month. Each daily component difference is weighted "
    "by strategy net wealth before that day and WML 1x net growth after that "
    "day, both within the month. The components sum to strategy minus WML "
    "compounded net return in arithmetic percentage points. Positive cost "
    "contributions indicate savings versus WML 1x."
)


def build_reports(
    ledgers: dict[str, pd.DataFrame], alarm: pd.Series, overlay: str = _CONDITIONAL
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Report the comparison ledgers and attribute the selected overlay's alarm months.

    Input returns, P&L, costs and turnover are fractions of capital. Dates are
    unique holding days and alarm flags are indexed by monthly periods.
    Gross P&L consists of the WML and hedge legs. Net P&L deducts the three
    effective daily costs, which are positive for a drag.

    The summary has one row per strategy and nonempty window. Dates are the
    intersection of the comparison ledgers, and recent ends on the last common date.
    Columns ending in ``_pct`` use percent, ``_pp`` use percentage points,
    and ``_x_per_year`` use multiples of capital per year. The alarm table
    reports compounded absolute net returns and contributions relative to WML.
    Both frames expose their methodology in ``attrs["methodology"]``.
    """
    dates = ledgers[_BASELINE].index
    strategies = tuple(dict.fromkeys((*_STRATEGIES, overlay)))
    for strategy in strategies[1:]:
        dates = dates.intersection(ledgers[strategy].index)
    dates = dates[dates >= _WINDOWS[0][1]].sort_values()
    if dates.empty:
        raise ValueError("The comparison ledgers have no common holding dates since 1950.")

    summary_rows = []
    for period, start, end in _WINDOWS:
        window_dates = dates[dates >= start]
        if end is not None:
            window_dates = window_dates[window_dates < end]
        if window_dates.empty:
            continue
        for strategy in strategies:
            summary_rows.append(
                {"period": period, "strategy": strategy, **_summarize(ledgers[strategy].loc[window_dates])}
            )
    summary = pd.DataFrame(summary_rows)
    summary.attrs["methodology"] = _SUMMARY_METHOD

    holding_months = dates.to_period("M")
    flagged = alarm.loc[holding_months].eq(1).to_numpy()
    alarm_rows = []
    for month, month_dates in pd.Series(dates[flagged], index=holding_months[flagged]).groupby(level=0):
        alarm_rows.append(_attribute_month(ledgers, month, pd.DatetimeIndex(month_dates), overlay))
    alarm_months = pd.DataFrame(alarm_rows, columns=_ALARM_COLUMNS)
    alarm_months["month"] = pd.PeriodIndex(alarm_months["month"], freq="M")
    alarm_months.attrs["methodology"] = _ALARM_METHOD
    return summary, alarm_months


def _daily_vol(returns: pd.Series) -> float:
    if len(returns) > 1 and returns.nunique(dropna=False) == 1 and pd.notna(returns.iloc[0]):
        return 0.0
    return returns.std(ddof=1)


def _summarize(ledger: pd.DataFrame) -> dict:
    net = ledger["net"]
    gross = ledger["gross"]
    net_vol = _daily_vol(net)
    gross_vol = _daily_vol(gross)
    annual_scale = math.sqrt(_DAYS_PER_YEAR)
    wealth = (1 + net).cumprod()
    drawdown = wealth / wealth.cummax().clip(lower=1) - 1
    monthly_growth = (1 + net).groupby(net.index.to_period("M")).prod()
    return {
        "start_date": net.index[0],
        "end_date": net.index[-1],
        "n_days": len(net),
        "n_months": len(monthly_growth),
        "net_sharpe": annual_scale * net.mean() / net_vol if net_vol > 0 else math.nan,
        "gross_sharpe": annual_scale * gross.mean() / gross_vol if gross_vol > 0 else math.nan,
        "annual_net_return_pct": 100 * _DAYS_PER_YEAR * net.mean(),
        "annual_gross_return_pct": 100 * _DAYS_PER_YEAR * gross.mean(),
        "net_vol_pct": 100 * annual_scale * net_vol,
        "gross_vol_pct": 100 * annual_scale * gross_vol,
        "max_drawdown_pct": 100 * drawdown.min(),
        "worst_month_pct": 100 * (monthly_growth.min() - 1),
        "crash_months": int(monthly_growth.lt(1 + _CRASH_THRESHOLD).sum()),
        "annual_cost_drag_pp": 100 * _DAYS_PER_YEAR * (gross - net).mean(),
        "stock_turnover_x_per_year": _DAYS_PER_YEAR * ledger["stock_turnover"].mean(),
        "hedge_turnover_x_per_year": _DAYS_PER_YEAR * ledger["hedge_turnover"].mean(),
    }


def _attribute_month(
    ledgers: dict[str, pd.DataFrame], month: pd.Period, dates: pd.DatetimeIndex, overlay: str
) -> dict:
    baseline = ledgers[_BASELINE].loc[dates]
    strategy = ledgers[overlay].loc[dates]
    differences = strategy[list(_EFFECTS)] - baseline[list(_EFFECTS)]
    differences[_COSTS] = -differences[_COSTS]
    if not np.allclose(
        differences.sum(axis=1, skipna=False), strategy["net"] - baseline["net"],
        rtol=0, atol=1e-12,
    ):
        raise ValueError(f"Daily P&L and costs do not reconcile to the net return gap in {month}.")

    strategy_growth = 1 + strategy["net"]
    baseline_growth = 1 + baseline["net"]
    strategy_before = strategy_growth.cumprod().shift(fill_value=1)
    baseline_after = baseline_growth.iloc[::-1].cumprod().shift(fill_value=1).iloc[::-1]
    # Telescoping the two products gives each daily difference the same weight
    # across its components, with strategy growth to its left and baseline to its right.
    effects = differences.mul(strategy_before * baseline_after, axis=0).sum() * 100
    return {
        "month": month,
        "n_days": len(dates),
        "wml_net_pct": 100 * (baseline_growth.prod() - 1),
        "strategy_net_pct": 100 * (strategy_growth.prod() - 1),
        "m3_cash_net_pct": 100 * ((1 + ledgers[_CASH].loc[dates, "net"]).prod() - 1),
        **effects.rename(_EFFECTS).to_dict(),
        "incremental_costs_pp": effects[_COSTS].sum(),
        "total_pp": 100 * (strategy_growth.prod() - baseline_growth.prod()),
    }
