"""Self-financing, monthly rebalanced deciles with explicit missing-data accounting.

CIZ DlyRet already contains terminal returns: never add a separate DLRET.
Unknown ordinary returns freeze the holding's mark (an assumption, not an observation).
Known terminal returns settle into zero-interest cash; unknown terminal returns use
an explicit recovery assumption. Non-tradable month-end positions stay in their
original decile across month boundaries and consume next month's capital budget.

Factor processing follows momentum_hedging/codes/12-2_momentum_daily_calculate.py: each
formation cross-section is clipped at WINSOR_QUANTILES and standardized (ddof=0). The
winsorized signal and z-score are reported; decile membership still uses the raw-signal
percentile breakpoints (clipping and standardizing preserve the order).

Timing (INFO_LAG_DAYS, 2026-12-03): the target portfolio for month t is computed after the close
of day T - INFO_LAG_DAYS, where T is the last trading day of month t-1, and bought at the close of
T. Market caps (weights), eligibility and breakpoints use records through T - INFO_LAG_DAYS only;
day T is used only to check that a security can be bought (active, priced, not delisting). With
INFO_LAG_DAYS = 1 the signal is known one trading day before the trade, so no return between the
signal and the fill is credited to the new portfolio. INFO_LAG_DAYS = 0 reproduces the earlier
same-close convention exactly.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


# =============================================================================
# Parameters
# =============================================================================

J = 12  # Formation window starts J months before the holding month (t-12).
K = 2  # Formation window ends K months before the holding month (t-2): t-1 is skipped.
MIN_OBS = 8  # Minimum monthly returns observed in the J-K+1 = 11-month window.
BREAKPOINTS = "all"  # Decile breakpoints from "all" eligible stocks or "nyse" stocks only.
INFO_LAG_DAYS = 1  # Trading days between the information date and the month-end trade (0 = same close).
GROUP_COUNT = 10  # Decile GROUP_COUNT has the highest momentum (winners); decile 1 the lowest.
MIN_STOCKS = 100  # Skip a formation month with fewer eligible stocks.
MIN_BREAKPOINT_STOCKS = 10  # Minimum stocks used to compute breakpoints.
WINSOR_QUANTILES = (0.01, 0.99)  # Cross-sectional clipping bounds before standardizing.
EXCHANGES = ("N", "A", "Q")  # Primary exchange: NYSE, NYSE American (AMEX), Nasdaq.
SECURITY_FILTERS = {
    "SecurityType": "EQTY",  # Equity securities.
    "SecuritySubType": "COM",  # Common stock.
    "ShareType": "NS",  # No special share type designation.
}
ACTIVE_STATUS = "A"  # TradingStatusFlg of an actively trading security.
DELIST_FLAG = "Y"  # DlyDelFlg on a delisting day.
TERMINAL_SCENARIOS = {  # Recovery assumed for a delisting day with a missing return.
    "base": 0.0,  # Last mark recovered.
    "terminal_loss100": -1.0,  # Total loss.
}
BATCH_SIZE = 250_000  # Parquet rows read per batch.
COLUMNS = [
    "PERMNO",  # Permanent security identifier.
    "DlyCalDt",  # Observation date.
    "DlyRet",  # Daily total return including terminal returns, in decimal units.
    "DlyCap",  # Market capitalization, in $ thousands.
    "PrimaryExch",  # Primary exchange code.
    *SECURITY_FILTERS,  # Security type fields.
    "DlyDelFlg",  # Delisting-day flag.
    "TradingStatusFlg",  # Trading status.
    "DlyRetMissFlg",  # Source reason for a missing return.
]


def _validate_parameters():
    """Reject invalid windows, group counts and clipping bounds."""
    for name, value in {"J": J, "K": K, "min_obs": MIN_OBS, "group_count": GROUP_COUNT,
                        "min_stocks": MIN_STOCKS, "min_breakpoint_stocks": MIN_BREAKPOINT_STOCKS,
                        "batch_size": BATCH_SIZE}.items():
        if not isinstance(value, (int, np.integer)) or isinstance(value, bool):
            raise ValueError(f"{name} must be an integer")
    if not J >= K >= 1 or not 1 <= MIN_OBS <= J - K + 1:
        raise ValueError("Require J >= K >= 1 and 1 <= min_obs <= J - K + 1")
    if GROUP_COUNT < 2 or MIN_STOCKS < GROUP_COUNT or MIN_BREAKPOINT_STOCKS < GROUP_COUNT:
        raise ValueError("Invalid group count or minimum cross-section sizes")
    if not 0 <= WINSOR_QUANTILES[0] < WINSOR_QUANTILES[1] <= 1:
        raise ValueError("Require 0 <= lower winsor quantile < upper <= 1")
    if BREAKPOINTS not in {"all", "nyse"} or not all(-1 <= v <= 0 for v in TERMINAL_SCENARIOS.values()):
        raise ValueError("Invalid breakpoints or terminal recovery assumption")
    if not isinstance(INFO_LAG_DAYS, (int, np.integer)) or isinstance(INFO_LAG_DAYS, bool) or INFO_LAG_DAYS < 0:
        raise ValueError("info_lag must be a non-negative integer")


# =============================================================================
# 1. Read daily records by month
# =============================================================================


def read_months(path, start, end):
    """Read all security records, without a survivorship/security-type filter."""
    pending = None
    previous_date = None
    for batch in pq.ParquetFile(path).iter_batches(batch_size=BATCH_SIZE, columns=COLUMNS):
        raw = batch.to_pandas()
        dates = pd.to_datetime(raw["DlyCalDt"])
        if not dates.is_monotonic_increasing:
            raise ValueError("Input must be sorted by date; do not silently reorder monthly chunks.")
        if previous_date is not None and dates.iloc[0] < previous_date:
            raise ValueError("Input batches overlap out of date order.")
        previous_date = dates.iloc[-1]
        d = pd.DataFrame({
            "PERMNO": raw.PERMNO.astype("int32"), "date": dates,
            "ret": raw.DlyRet.astype("float64"), "cap": raw.DlyCap.astype("float64"),
            "exchange": raw.PrimaryExch.astype("category"),
            "eligible": np.logical_and.reduce([raw[c] == v for c, v in SECURITY_FILTERS.items()]),
            "delist": raw.DlyDelFlg.eq(DELIST_FLAG),
            "active": raw.TradingStatusFlg.eq(ACTIVE_STATUS),
            "return_flag": raw.DlyRetMissFlg.astype("category"),
        })
        d = d.loc[d.date.between(pd.Timestamp(start), pd.Timestamp(end))]
        if d.empty:
            continue
        d["tradable"] = d.active & d.cap.gt(0) & d.ret.notna() & ~d.delist
        if pending is not None:
            d = pd.concat([pending, d], ignore_index=True)
        period = d.date.dt.to_period("M")
        last = period.iloc[-1]
        for month, frame in d.loc[period != last].groupby(period[period != last], sort=True):
            yield month, _validate_month(frame)
        pending = d.loc[period == last].copy()
    if pending is not None and not pending.empty:
        yield pending.date.iloc[0].to_period("M"), _validate_month(pending)


def _validate_month(d):
    if d.duplicated(["date", "PERMNO"]).any():
        raise ValueError("Duplicate security/date records require source-level resolution.")
    if ((d.ret < -1) | np.isinf(d.ret)).any():
        raise ValueError("Invalid raw returns: expected missing or finite values >= -1.")
    return d.sort_values(["date", "PERMNO"]).reset_index(drop=True)


# =============================================================================
# 2. Historical signals and cross-sectional groups
# =============================================================================


def winsorized_zscore(signal, quantiles=WINSOR_QUANTILES):
    """Clip one cross-section at its quantiles, then standardize (ddof=0).

    Same steps as 12-2_momentum_daily_calculate.py. Returns (winsorized, z_score); z_score is
    missing when the clipped cross-section has no dispersion.
    """
    low, high = signal.quantile(quantiles)
    winsor = signal.clip(low, high)
    scale = winsor.std(ddof=0)
    if not np.isfinite(scale) or scale == 0:
        return winsor, pd.Series(np.nan, index=signal.index)
    return winsor, (winsor - winsor.mean()) / scale


def form_targets(path, start, end, J=J, K=K, min_obs=MIN_OBS, breakpoints=BREAKPOINTS,
                 info_lag=INFO_LAG_DAYS):
    """Point-in-time formation eligibility; later classifications never erase returns.

    info_lag: weights, eligibility and breakpoints use records through the close of the
    info_lag-th trading day before the month-end T; T itself only confirms the security can
    be bought. 0 reproduces the same-close convention.
    """
    _validate_parameters()
    if not (J >= K >= 1) or breakpoints not in {"all", "nyse"}:
        raise ValueError("Invalid formation parameters.")
    if not isinstance(info_lag, (int, np.integer)) or isinstance(info_lag, bool) or info_lag < 0:
        raise ValueError("info_lag must be a non-negative integer")
    if info_lag > 0 and K < 2:
        raise ValueError("K = 1 puts the formation month's full return, including day T, in the signal.")
    monthly = []
    counts = {"raw_rows": 0, "raw_delisting_rows": 0,
              "delisting_rows_failing_old_type_filter": 0, "raw_missing_terminal_returns": 0,
              "formation_months_without_zscore": 0}
    for month, d in read_months(path, start, end):
        counts["raw_rows"] += len(d)
        counts["raw_delisting_rows"] += int(d.delist.sum())
        counts["delisting_rows_failing_old_type_filter"] += int((d.delist & ~d.eligible).sum())
        counts["raw_missing_terminal_returns"] += int((d.delist & d.ret.isna()).sum())
        # Missing returns have no observed growth. All-missing months remain unknown.
        stock_return = (1 + d.ret).groupby(d.PERMNO).prod(min_count=1) - 1
        days = np.sort(d.date.unique())
        trade_day = days[-1]  # T: month-end close at which the new portfolio is bought.
        info_day = days[-1 - info_lag] if len(days) > info_lag else None  # T - info_lag.
        # Caps, status and exchange as of the information close; nothing later than info_day.
        info = d.loc[d.date.le(info_day)] if info_day is not None else d.iloc[:0]
        last = info.drop_duplicates("PERMNO", keep="last").set_index("PERMNO")
        last = last[["date", "cap", "exchange", "eligible", "tradable", "delist"]]
        last = last.reindex(stock_return.index)  # Keep month returns of securities first seen after info_day.
        last["ret"] = stock_return
        # Day T is used only to check that the security can be bought at the close (no prices used).
        buyable = d.loc[d.date.eq(trade_day)].set_index("PERMNO").tradable.reindex(last.index, fill_value=False)
        at_info_close = last.date.eq(info_day) if info_day is not None else False
        last["eligible"] = (last.eligible.eq(True) & at_info_close & last.tradable.eq(True)
                            & ~last.delist.eq(True) & buyable.eq(True))
        last["month"] = month
        monthly.append(last.reset_index())
    panel = pd.concat(monthly, ignore_index=True)
    months = pd.period_range(panel.month.min(), panel.month.max(), freq="M")
    wide = lambda c: panel.pivot(index="month", columns="PERMNO", values=c).reindex(months)
    returns = wide("ret")
    cap = wide("cap").where(lambda x: x > 0)
    eligible = wide("eligible").astype("boolean").fillna(False).astype(bool)
    exchange = wide("exchange")
    # Product directly handles a -100% month without replacing -inf in a log window.
    length = J - K + 1
    growth = (1 + returns).rolling(length, min_periods=min_obs).apply(np.nanprod, raw=True)
    momentum = growth.shift(K - 1) - 1
    valid = (eligible & cap.notna() & cap.shift(J).notna() & exchange.isin(EXCHANGES)
             & returns.shift(K - 1).notna() & momentum.notna())
    targets, rows = {}, []
    for month in months[1:]:
        formation = month - 1
        ids = valid.columns[valid.loc[formation]]
        if len(ids) < MIN_STOCKS:
            continue
        signal = momentum.loc[formation, ids]
        winsor, z_score = winsorized_zscore(signal)
        counts["formation_months_without_zscore"] += int(z_score.isna().all())
        source = signal[exchange.loc[formation, ids] == "N"] if breakpoints == "nyse" else signal
        if len(source) < MIN_BREAKPOINT_STOCKS:
            raise ValueError(f"Insufficient breakpoint stocks in {formation}")
        step = 100 / GROUP_COUNT
        cuts = np.percentile(source, np.arange(step, 100, step))
        decile = pd.Series(np.searchsorted(cuts, signal, side="right") + 1, index=ids)
        for k in range(1, GROUP_COUNT + 1):
            members = ids[decile == k]
            weights = cap.loc[formation, members].astype(float)
            targets[(month, k)] = weights
            rows.extend({"month": str(month), "formation_month": str(formation),
                         "PERMNO": int(i), "dec10": k, "formation_cap": float(weights[i]),
                         "momentum": float(signal[i]), "momentum_winsor": float(winsor[i]),
                         "z_score": float(z_score[i])} for i in members)
    return targets, pd.DataFrame(rows), counts


# =============================================================================
# 3. Daily security/cash accounting
# =============================================================================


def account_month(d, target_cap, carried=None, missing_terminal_return=0.0, exhausted=False):
    """One decile, normalized to one unit at month start; no intra-month redistribution.

    carried maps PERMNO to its last month-end share of total portfolio assets.
    Terminal cash is held until rebalance. Missing nonterminal observations stay in
    the denominator, including at month-end; non-tradable shares carry forward.
    """
    if not -1 <= missing_terminal_return <= 0:
        raise ValueError("Terminal sensitivity must be between -100% and 0%.")
    carried = carried or {}
    dates = pd.DatetimeIndex(sorted(d.date.unique()), name="date")
    target_cap = target_cap.drop(index=list(carried), errors="ignore")
    ids = pd.Index(sorted(set(target_cap.index) | set(carried)), name="PERMNO", dtype="int64")
    initial = pd.Series(0.0, index=ids)
    if not exhausted:
        for stock, weight in carried.items():
            initial.loc[stock] = weight
        budget = 1.0 - initial.sum()
        if budget < -1e-10:
            raise ValueError("Carried securities exceed available capital.")
        if len(target_cap) and target_cap.sum() > 0:
            initial.loc[target_cap.index] += max(0.0, budget) * target_cap / target_cap.sum()
    free_cash = max(0.0, (0.0 if exhausted else 1.0) - initial.sum())
    subset = d[d.PERMNO.isin(ids)]
    def matrix(col):
        return subset.pivot(index="date", columns="PERMNO", values=col).reindex(index=dates, columns=ids)
    raw = matrix("ret").to_numpy(dtype=float)
    present = matrix("active").notna().to_numpy()
    terminal = matrix("delist").fillna(False).to_numpy(dtype=bool)
    tradable = matrix("tradable").fillna(False).to_numpy(dtype=bool)
    eligible = matrix("eligible").fillna(False).to_numpy(dtype=bool)
    flags = matrix("return_flag").astype(object).fillna("NO_ROW").to_numpy(dtype=str)
    n, m = raw.shape
    sec = initial.to_numpy().copy()
    cash = np.zeros(m)
    closed = np.zeros(m, dtype=bool)
    store = {c: np.zeros((n, m)) for c in ["security_open", "security_close", "cash_open", "cash_close", "applied_return", "pnl"]}
    missing = np.zeros((n, m), dtype=bool)
    events = np.zeros((n, m), dtype=bool)
    daily = []
    for j, day in enumerate(dates):
        sec0, cash0 = sec.copy(), cash.copy()
        nav0 = sec0.sum() + cash0.sum() + free_cash
        held = (sec0 > 0) & ~closed
        terminal_today = terminal[j] & held
        missing[j] = held & np.isnan(raw[j])
        applied = np.where(held & np.isfinite(raw[j]), raw[j], 0.0)
        applied[terminal_today & np.isnan(raw[j])] = missing_terminal_return
        sec = sec0 * (1 + applied)
        cash[terminal_today] += sec[terminal_today]
        sec[terminal_today] = 0.0
        closed |= terminal_today
        events[j] = terminal_today
        pnl = sec + cash - sec0 - cash0
        nav1 = sec.sum() + cash.sum() + free_cash
        r = pnl.sum() / nav0 if nav0 > 0 else 0.0
        assert np.isclose(nav1, nav0 + pnl.sum(), rtol=1e-12, atol=1e-12)
        daily.append({"date": day, "ret": r, "nav_open": nav0, "nav_close": nav1,
                      "security_value": sec.sum(), "cash_value": cash.sum() + free_cash,
                      "unallocated_cash": free_cash,
                      "missing_mark_weight": sec0[missing[j]].sum() / nav0 if nav0 > 0 else 0.0})
        for key, value in [("security_open", sec0), ("security_close", sec), ("cash_open", cash0),
                           ("cash_close", cash), ("applied_return", applied), ("pnl", pnl)]:
            store[key][j] = value
    daily = pd.DataFrame(daily).set_index("date")
    initial_nav = initial.sum() + free_cash
    ending_nav = sec.sum() + cash.sum() + free_cash
    monthly_return = ending_nav / initial_nav - 1 if initial_nav > 0 else 0.0
    compounded = (1 + daily.ret).prod() - 1
    assert abs(monthly_return - compounded) < 1e-10
    locked = (sec > 0) & ~tradable[-1] & ~closed
    carry = {int(ids[i]): float(sec[i] / ending_nav) for i in np.flatnonzero(locked)} if ending_nav > 0 else {}
    ledger = pd.DataFrame({"date": np.repeat(dates.values, m), "PERMNO": np.tile(ids.to_numpy(), n),
                           "month_start_weight": np.tile(initial.to_numpy(), n),
                           "carried_from_prior_month": np.tile(ids.isin(carried), n),
                           "raw_return": raw.ravel(), "row_present": present.ravel(),
                           "source_return_flag": flags.ravel(), "delist_event": events.ravel(),
                           "missing_mark": missing.ravel(),
                           "missing_terminal": (events & np.isnan(raw)).ravel(),
                           "fails_formation_type_filter": (~eligible & present).ravel()})
    for key, value in store.items():
        ledger[key] = value.ravel()
    event_rows = ledger.loc[ledger.delist_event].copy()
    summary = {"monthly_return": monthly_return, "daily_compound": compounded,
               "reconciliation_error": monthly_return - compounded,
               "carried_in_count": len(carried), "carried_out_count": len(carry),
               "carried_out_weight": sum(carry.values()), "held_delisting_events": len(event_rows),
               "missing_terminal_events": int(event_rows.missing_terminal.sum()),
               "missing_mark_security_days": int(missing.sum()), "initial_positions": len(ids),
               "terminal_cash_weight_end": cash.sum() / ending_nav if ending_nav > 0 else 0.0}
    return daily, summary, carry, ledger, event_rows, ending_nav == 0


# =============================================================================
# 4. Run all deciles and save outputs
# =============================================================================


def run_accounting(path, start, end, targets, out, tag):
    """Two explicit terminal-recovery assumptions, with complete base-case ledgers."""
    out = Path(out)
    _validate_parameters()
    groups = range(1, GROUP_COUNT + 1)
    carry = {s: {k: {} for k in groups} for s in TERMINAL_SCENARIOS}
    exhausted = {s: {k: False for k in groups} for s in carry}
    daily_rows, monthly_rows, event_rows = [], [], []
    writer = None
    ledger_rows = 0
    try:
        for month, frame in read_months(path, start, end):
            if (month, 1) not in targets:
                continue
            for k in groups:
                for scenario, terminal_return in TERMINAL_SCENARIOS.items():
                    dd, sm, next_carry, ledger, ev, dead = account_month(
                        frame, targets[(month, k)], carry[scenario][k], terminal_return, exhausted[scenario][k])
                    carry[scenario][k], exhausted[scenario][k] = next_carry, dead
                    dd = dd.reset_index().assign(dec10=k, scenario=scenario)
                    daily_rows.append(dd)
                    monthly_rows.append({"date": month.to_timestamp(how="end").normalize(),
                                         "dec10": k, "scenario": scenario,
                                         "qsize": len(targets[(month, k)]),
                                         "totme": targets[(month, k)].sum() / 1000, **sm})
                    if scenario == "base":
                        ledger.insert(1, "dec10", np.int8(k))
                        ledger["PERMNO"] = ledger.PERMNO.astype("int32")
                        table = pa.Table.from_pandas(ledger, preserve_index=False)
                        if writer is None:
                            writer = pq.ParquetWriter(out / f"A_holdings_daily_{tag}.parquet", table.schema, compression="zstd")
                            ledger.head(1000).to_csv(out / f"A_holdings_preview_{tag}.csv", index=False)
                        writer.write_table(table)
                        ledger_rows += len(ledger)
                        if len(ev):
                            event_rows.append(ev.assign(dec10=k))
            if month.month == 12 or month == max(t for t, _ in targets):
                print(f"Accounted through {month}; daily ledger rows: {ledger_rows:,}", flush=True)
    finally:
        if writer is not None:
            writer.close()
    dd = pd.concat(daily_rows, ignore_index=True)
    mm = pd.DataFrame(monthly_rows)
    assert mm.reconciliation_error.abs().max() < 1e-10
    dd.to_csv(out / f"A_deciles_daily_{tag}.csv", index=False)
    mm.to_csv(out / f"A_reconciliation_{tag}.csv", index=False)
    ev = pd.concat(event_rows, ignore_index=True) if event_rows else pd.DataFrame()
    ev.to_csv(out / f"A_held_delisting_events_{tag}.csv", index=False)
    for scenario in carry:
        suffix = "" if scenario == "base" else "_terminal_loss100"
        monthly = mm.loc[mm.scenario.eq(scenario)].rename(columns={"monthly_return": "mmret"})
        monthly[["date", "dec10", "qsize", "totme", "mmret"]].to_csv(out / f"A_deciles_monthly_{tag}{suffix}.csv", index=False)
        for frequency, source, value in [("daily", dd[dd.scenario.eq(scenario)], "ret"),
                                         ("monthly", monthly, "mmret")]:
            legs = source.pivot(index="date", columns="dec10", values=value)
            wml = pd.DataFrame({"LOS": legs[1], "WIN": legs[GROUP_COUNT], "WML": legs[GROUP_COUNT] - legs[1]})
            wml.to_csv(out / f"A_wml_{frequency}_{tag}{suffix}.csv")
    summary = {"ledger_rows": ledger_rows,
               "maximum_leg_reconciliation_error": float(mm.reconciliation_error.abs().max()),
               "base_held_delisting_events_all_deciles": len(ev),
               "base_held_delisting_events_WIN_LOS": int(ev.dec10.isin([1, GROUP_COUNT]).sum()) if len(ev) else 0,
               "base_missing_terminal_events_all_deciles": int(ev.missing_terminal.sum()) if len(ev) else 0,
               "base_missing_terminal_events_WIN_LOS": int(ev.loc[ev.dec10.isin([1, GROUP_COUNT]), "missing_terminal"].sum()) if len(ev) else 0,
               "base_carry_out_security_months": int(mm.loc[mm.scenario.eq("base"), "carried_out_count"].sum()),
               "last_date": str(dd.date.max().date()),
               "base_unresolved_positions_at_sample_end": {str(k): carry["base"][k] for k in carry["base"] if carry["base"][k]}}
    (out / f"A_accounting_validation_{tag}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary, mm, dd
