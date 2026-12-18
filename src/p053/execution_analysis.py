"""Exploratory participation capacity and monthly execution-cost scenarios.

Notebook I remains the frozen main analysis. Capacity first reproduces its
target-weight turnover proxy, then varies participation and execution days.
Cost scenarios use net stock orders rebuilt from the accounting ledger, including
pre-trade drift and changes in the frozen monthly DM2016 exposure. They are cost
estimates, not observed fills or a new net-return backtest.
"""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .paths import ROOT, DATA, RESULTS as OUT
RAW = DATA / "USstock_daily_20050101_20260331.parquet"
PARTICIPATIONS = (0.05, 0.10, 0.20)
HORIZONS = (1, 3, 5)
AUMS = (10_000_000.0, 100_000_000.0, 500_000_000.0)
IMPACT_COEFFICIENTS = (0.0, 0.25, 0.50, 1.0)
LINEAR_BP = 10.0
MIN_VOL_OBS = 10
FOCUS = "DM2016, monthly rebalancing"
CACHE_VERSION = 1


def file_sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def weighted_quantile95(values, weights):
    """Notebook I's dollar-weighted 95th percentile; missing liquidity is infinite."""
    x, w = np.asarray(values, float), np.asarray(weights, float)
    valid = np.isfinite(w) & (w > 0)
    x, w = x[valid], w[valid]
    if not len(x):
        return 0.0
    x = np.where(np.isfinite(x), x, np.inf)
    order = np.argsort(x)
    cumulative = np.cumsum(w[order]) / w.sum()
    index = min(np.searchsorted(cumulative, 0.95), len(order) - 1)
    return float(x[order][index])


def capacity_dollars(order_weights, adv, participation, days):
    """Largest AUM at which at least 95% of order dollars meet the ADV limit."""
    if not 0 < participation <= 1 or int(days) != days or days < 1:
        raise ValueError("Require participation in (0, 1] and positive integer days")
    q, v = np.asarray(order_weights, float), np.asarray(adv, float)
    if np.any(q < 0):
        raise ValueError("Order weights must be nonnegative")
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(v > 0, q / (participation * v), np.inf)
    value = weighted_quantile95(ratio, q)
    return float(days / value) if value > 0 else np.inf


def monthly_dm_weights(b2):
    """Decisions at each month-end; the new weight is first executable next session."""
    dates = pd.Series(b2.index, index=b2.index)
    month_end = dates.groupby(b2.index.to_period("M")).transform("max").eq(dates)
    return b2["w_DM2016_realtime"].where(month_end).ffill()


def capacity_sensitivity(out=OUT):
    """Reproduce I's capacity convention before changing the ADV participation."""
    out = Path(out)
    formation = pd.read_csv(out / "A_formation_holdings_12_2.csv", usecols=[
        "month", "formation_month", "PERMNO", "dec10", "formation_cap"])
    formation = formation[formation.dec10.isin([1, 10])].copy()
    formation["w"] = formation.formation_cap / formation.groupby(["month", "dec10"]).formation_cap.transform("sum")
    adv = pd.read_csv(out / "D_adv_monthly.csv")
    formation = formation.merge(adv, left_on=["PERMNO", "formation_month"],
                                right_on=["PERMNO", "ym"], how="left")
    months = sorted(formation.month.unique())
    records = []
    for dec, leg in [(1, "losers"), (10, "winners")]:
        groups = {m: g.set_index("PERMNO") for m, g in formation[formation.dec10.eq(dec)].groupby("month")}
        for m0, m1 in zip(months[:-1], months[1:]):
            if pd.Period(m1, "M") != pd.Period(m0, "M") + 1:
                continue
            old, new = groups[m0], groups[m1]
            ids = old.index.union(new.index)
            dw = (new.w.reindex(ids).fillna(0) - old.w.reindex(ids).fillna(0)).abs()
            # Preserve I's documented exiting-stock fallback exactly for reproduction.
            known_adv = new.adv.reindex(ids).fillna(old.adv.reindex(ids))
            for participation in PARTICIPATIONS:
                for days in HORIZONS:
                    records.append({"month": m1, "leg": leg, "participation": participation,
                                    "execution_days": days,
                                    "leg_capacity_M": capacity_dollars(dw, known_adv, participation, days) / 1e6})
    monthly = pd.DataFrame(records)
    b2 = pd.read_csv(out / "B2_strategies_daily.csv", index_col=0, parse_dates=True)
    exposure95 = monthly_dm_weights(b2).loc["2006-03-01":].abs().quantile(0.95)
    table = monthly.groupby(["leg", "participation", "execution_days"]).leg_capacity_M.agg(
        median_leg_capacity_M="median", stressed_leg_capacity_M=lambda s: s.quantile(0.25)).reset_index()
    table["exposure95"] = exposure95
    table["strategy_capacity_M"] = table.median_leg_capacity_M / exposure95
    table["strategy_stressed_capacity_M"] = table.stressed_leg_capacity_M / exposure95
    binding = table.loc[table.groupby(["participation", "execution_days"]).strategy_capacity_M.idxmin()].copy()
    binding["strategy"] = FOCUS
    return monthly, table, binding


def net_stock_orders(old_loser, old_winner, new_loser, new_winner, old_exposure, new_exposure):
    """Net signed stock orders across both legs, relative to constant fund AUM."""
    old = old_winner.subtract(old_loser, fill_value=0) * old_exposure
    new = new_winner.subtract(new_loser, fill_value=0) * new_exposure
    return new.subtract(old, fill_value=0).fillna(0)


def ledger_month_states(out=OUT):
    """Read only the loser/winner month-opening and month-closing security weights."""
    out = Path(out)
    nav = pd.read_csv(out / "A_deciles_daily_12_2.csv", usecols=["date", "dec10", "scenario", "nav_close"],
                      parse_dates=["date"])
    nav = nav[nav.scenario.eq("base")].set_index(["date", "dec10"]).nav_close
    pf = pq.ParquetFile(out / "A_holdings_daily_12_2.parquet")
    dec_index = pf.schema_arrow.get_field_index("dec10")
    columns = ["date", "dec10", "PERMNO", "month_start_weight", "carried_from_prior_month", "security_close"]
    states = {}
    for i in range(pf.num_row_groups):
        stat = pf.metadata.row_group(i).column(dec_index).statistics
        if stat is not None and stat.min == stat.max and stat.min not in (1, 10):
            continue
        frame = pf.read_row_group(i, columns=columns).to_pandas()
        for dec, g in frame[frame.dec10.isin([1, 10])].groupby("dec10"):
            month = g.date.iloc[0].to_period("M")
            assert g.date.dt.to_period("M").eq(month).all(), "Ledger row group must hold one month"
            first = g[g.date.eq(g.date.min())].set_index("PERMNO")
            last = g[g.date.eq(g.date.max())].set_index("PERMNO")
            states.setdefault(month, {})[int(dec)] = {
                "start": first.month_start_weight, "end": last.security_close / nav.loc[(g.date.max(), dec)],
                "locked": first.carried_from_prior_month.astype(bool), "decision_date": g.date.max()}
    return states


def build_orders(out=OUT):
    """Opening target weights contain no first-session realized return.

    Drifted old positions and locked carry are retained from the prior close.
    Changes in locked positions are requested but marked unavailable, not silently
    treated as filled. Short-sale availability is not observed by this dataset.
    """
    out = Path(out)
    states = ledger_month_states(out)
    b2 = pd.read_csv(out / "B2_strategies_daily.csv", index_col=0, parse_dates=True)
    exposure = monthly_dm_weights(b2)
    rows = []
    for old_month, new_month in zip(sorted(states)[:-1], sorted(states)[1:]):
        if new_month != old_month + 1:
            continue
        old, new = states[old_month], states[new_month]
        decision = old[1]["decision_date"]
        loc = exposure.index.get_indexer([decision])[0]
        if loc < 1:
            continue
        old_w, new_w = exposure.iloc[loc - 1], exposure.iloc[loc]
        if not np.isfinite([old_w, new_w]).all():
            continue
        order = net_stock_orders(old[1]["end"], old[10]["end"], new[1]["start"], new[10]["start"], old_w, new_w)
        locked = new[1]["locked"].reindex(order.index).fillna(False) | new[10]["locked"].reindex(order.index).fillna(False)
        d = pd.DataFrame({"PERMNO": order.index, "signed_order_weight": order.values,
                          "locked": locked.values, "decision_date": decision,
                          "execution_month": str(new_month), "liquidity_month": str(old_month)})
        rows.append(d[d.signed_order_weight.abs().gt(1e-14)])
    result = pd.concat(rows, ignore_index=True)
    result["abs_order_weight"] = result.signed_order_weight.abs()
    return result


def liquidity_from_batches(batches, min_obs=MIN_VOL_OBS):
    """Prior-month ADV and daily return volatility, with batch-boundary invariance."""
    pieces = []
    for d in batches:
        d = d.copy()
        d["ym"] = pd.to_datetime(d.DlyCalDt).dt.to_period("M").astype(str)
        r = d.DlyRet.where(np.isfinite(d.DlyRet) & d.DlyRet.ge(-1))
        d["ret"] = r
        d["ret_squared"] = r * r
        d["dollar_volume"] = d.DlyPrcVol.where(np.isfinite(d.DlyPrcVol) & d.DlyPrcVol.ge(0))
        pieces.append(d.groupby(["PERMNO", "ym"]).agg(
            ret_sum=("ret", "sum"), ret_sumsq=("ret_squared", "sum"), ret_count=("ret", "count"),
            vol_sum=("dollar_volume", "sum"), vol_count=("dollar_volume", "count")))
    a = pd.concat(pieces).groupby(level=[0, 1]).sum()
    n = a.ret_count
    variance = ((a.ret_sumsq - a.ret_sum.pow(2) / n) / (n - 1)).clip(lower=0)
    a["sigma_daily"] = np.sqrt(variance).where(n >= min_obs)
    a["adv"] = a.vol_sum / a.vol_count
    return a[["sigma_daily", "adv", "ret_count", "vol_count"]].reset_index()


def load_liquidity(source=RAW, out=OUT):
    source, out = Path(source), Path(out)
    fingerprint = {"source_sha256": file_sha256(source), "cache_version": CACHE_VERSION, "min_vol_obs": MIN_VOL_OBS}
    cache, metadata = out / "K_liquidity_monthly.parquet", out / "K_liquidity_metadata.json"
    if cache.exists() and metadata.exists() and json.loads(metadata.read_text()) == fingerprint:
        return pd.read_parquet(cache)
    print("Rebuilding K monthly liquidity estimates from raw daily data.", flush=True)
    pf = pq.ParquetFile(source)
    batches = (b.to_pandas() for b in pf.iter_batches(batch_size=250_000,
                columns=["PERMNO", "DlyCalDt", "DlyRet", "DlyPrcVol"]))
    result = liquidity_from_batches(batches)
    result.to_parquet(cache, index=False)
    metadata.write_text(json.dumps(fingerprint, indent=2), encoding="utf-8")
    return result


def equal_child_cost(order_dollars, adv, sigma_daily, days, linear_bp=LINEAR_BP, impact_coefficient=0.5):
    """Assumed temporary cost: q*c + q*eta*sigma*sqrt((q/D)/ADV).

    This is an uncalibrated scenario; it is not the Almgren-Chriss calibrated
    optimal trajectory or a claim that permanent impact resets every day.
    """
    if int(days) != days or days < 1 or linear_bp < 0 or impact_coefficient < 0:
        raise ValueError("Invalid execution assumptions")
    q, adv, sigma = np.broadcast_arrays(np.asarray(order_dollars, float), np.asarray(adv, float),
                                        np.asarray(sigma_daily, float))
    if np.any(q < 0):
        raise ValueError("Order size must be nonnegative")
    valid = np.isfinite(q) & np.isfinite(adv) & (adv > 0) & np.isfinite(sigma) & (sigma >= 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        participation = q / (days * adv)
        linear = np.where(valid, q * linear_bp / 1e4, np.nan)
        impact = np.where(valid, q * impact_coefficient * sigma * np.sqrt(participation), np.nan)
    return linear, impact, participation, valid


def execution_cost_sensitivity(orders, liquidity, out=OUT):
    """Keep requested orders fixed across schedules; disclose incomplete feasibility.

    Report estimates for all priced orders and, separately, a common basket that
    meets the chosen participation limit even for the one-day schedule. The latter
    is identical across D=1/3/5, so quantities do not create artificial cost savings.
    """
    data = orders.merge(liquidity, left_on=["PERMNO", "liquidity_month"],
                        right_on=["PERMNO", "ym"], how="left", validate="many_to_one")
    rows = []
    periods = {"2006-2026": ("2006-03", "2026-03"), "2024-2026 recent": ("2024-01", "2026-03")}
    for label, (start, end) in periods.items():
        d = data[data.execution_month.between(start, end)].copy()
        months = d.execution_month.nunique()
        weights = d.abs_order_weight.to_numpy()
        requested = weights.sum()
        for aum in AUMS:
            q = weights * aum
            priced = (~d.locked.to_numpy()) & np.isfinite(d.adv) & d.adv.gt(0) & np.isfinite(d.sigma_daily)
            priced = np.asarray(priced)
            required_participation = np.divide(q, d.adv.to_numpy(), out=np.full(len(q), np.inf),
                                                where=np.isfinite(d.adv.to_numpy()) & (d.adv.to_numpy() > 0))
            for participation in PARTICIPATIONS:
                common = priced & (required_participation <= participation)
                common_weight = weights[common].sum()
                for days in HORIZONS:
                    feasible = priced & (required_participation / days <= participation)
                    for coefficient in IMPACT_COEFFICIENTS:
                        linear, impact, parts, valid = equal_child_cost(q, d.adv, d.sigma_daily, days,
                                                                     impact_coefficient=coefficient)
                        annual = 12 / months
                        rows.append({"period": label, "aum_M": aum / 1e6, "participation_limit": participation,
                            "execution_days": days, "impact_coefficient": coefficient, "months": months,
                            "annual_requested_turnover": requested * annual,
                            "priced_order_dollars_pct": 100 * weights[priced].sum() / requested,
                            "locked_order_dollars_pct": 100 * weights[d.locked.to_numpy()].sum() / requested,
                            "complete_orders_within_limit_pct": 100 * weights[feasible].sum() / requested,
                            "common_feasible_basket_pct": 100 * common_weight / requested,
                            "annual_linear_cost_bps_AUM_priced": linear[priced].sum() / aum * 1e4 * annual,
                            "annual_temporary_impact_bps_AUM_priced": impact[priced].sum() / aum * 1e4 * annual,
                            "annual_total_cost_bps_AUM_priced": (linear[priced] + impact[priced]).sum() / aum * 1e4 * annual,
                            "common_basket_cost_bps_traded": (linear[common] + impact[common]).sum() / (aum * common_weight) * 1e4 if common_weight else np.nan})
    return data, pd.DataFrame(rows)


def run(out=OUT):
    out = Path(out)
    monthly, legs, binding = capacity_sensitivity(out)
    orders = build_orders(out)
    liquidity = load_liquidity(out=out)
    detail, cost = execution_cost_sensitivity(orders, liquidity, out)
    for name, frame in {"K_capacity_monthly": monthly, "K_capacity_by_leg": legs,
                        "K_capacity_sensitivity": binding, "K_execution_orders": detail,
                        "K_execution_cost_sensitivity": cost}.items():
        frame.to_csv(out / f"{name}.csv", index=False)
    with pd.ExcelWriter(out / "K_summary.xlsx") as writer:
        binding.to_excel(writer, sheet_name="Capacity sensitivity", index=False)
        legs.to_excel(writer, sheet_name="Capacity by leg", index=False)
        cost.to_excel(writer, sheet_name="Execution cost scenarios", index=False)
    return binding, cost, detail


if __name__ == "__main__":
    capacity, costs, orders = run()
    print("EXPLORATORY: main strategy and selection are unchanged.")
    print(capacity.to_string(index=False))
    print(costs[(costs.aum_M.eq(100)) & costs.impact_coefficient.eq(.5) & costs.participation_limit.eq(.1)].to_string(index=False))
