"""Trading clocks and daily ledgers shared by M3 strategies."""
import numpy as np
import pandas as pd

from . import strategy_core as sc


def positions(timed, alarm):
    """Close targets for the next holding day, including a switch at the prior month-end.

    H already indexed its forecasts by the month being predicted. On the last
    sample date there is no next holding day; retain the last observed regime.
    """
    months = timed.index.to_period("M")
    state = alarm.reindex(months)
    if not state.isin([0, 1]).all():
        raise ValueError("Missing or invalid M3 alarm on the trading calendar")
    gate = pd.Series(state.to_numpy(), index=timed.index)
    gate = gate.shift(-1, fill_value=gate.iloc[-1])
    return timed.where(gate.eq(1), 1.), gate


def ledger(wml, factors, beta, target, gate, resort, fee_beta=None):
    """I's close-date costs, previous-close WML weights and D's holding-day betas.

    I books its 1 bp fee on changes in close weights times the same row's beta.
    D labels beta by the return day it hedges (estimated through the previous close).
    Use each convention exactly as published; held_* records the P&L exposure.
    Costs exported here are additive drags after the multiplicative cost convention.
    """
    held = target.shift(1)
    exposure = (target * gate).shift(1)
    held_hedge = -beta.mul(exposure, axis=0)
    fee_positions = (beta if fee_beta is None else fee_beta).mul(-target * gate, axis=0)
    hedge_turnover = fee_positions.diff().abs().sum(axis=1, min_count=len(beta.columns))
    stock_turnover = 2 * target.diff().abs() + target.abs() * resort
    wml_pnl = held * wml
    hedge_pnl = (held_hedge * factors).sum(axis=1, min_count=len(beta.columns))
    gross = wml_pnl + hedge_pnl
    stock_cost = (1 + gross) * (stock_turnover * 10 / 1e4)
    hedge_cost = (1 + gross - stock_cost) * (hedge_turnover / 1e4)
    borrow = sc.borrow_cost(target, .015, .005)
    return pd.DataFrame({
        "held_wml": held, "close_wml": target, "wml_pnl": wml_pnl, "hedge_pnl": hedge_pnl,
        "gross": gross, "stock_turnover": stock_turnover, "hedge_turnover": hedge_turnover,
        "stock_cost": stock_cost, "hedge_cost": hedge_cost, "borrow_cost": borrow,
        "net": gross - stock_cost - hedge_cost - borrow,
    }).join(held_hedge.add_prefix("held_"))


def _formation_days(months):
    """Include the initial seed close and all observed month boundaries."""
    formation = np.r_[months[:-1] != months[1:], False]
    formation[0] = True
    return formation


def monthly_positions(timed, alarm):
    """Fix the next month's DM2016 position at its formation close."""
    formation = _formation_days(timed.index.to_period("M"))
    return positions(timed.where(formation).ffill(), alarm)


def monthly_book(wml, factors, beta, timed, alarm, resort):
    """Hold the formation weight and all three factor targets for the entire month.

    D labels the beta known at the formation close by the first holding day.
    I's fee proxy uses the beta labelled by the formation close itself. Sample
    each once on its own clock. Do not refresh at an artificial sample endpoint.
    """
    months = timed.index.to_period("M")
    formation = _formation_days(months)
    weight, gate = monthly_positions(timed, alarm)
    first_day = ~months.duplicated()
    held_beta = beta.loc[first_day].reindex(beta.index, method="ffill")
    fee_beta = beta.loc[formation].reindex(beta.index, method="ffill")
    return ledger(wml, factors, held_beta, weight, gate, resort, fee_beta)
