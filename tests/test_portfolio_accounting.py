"""Run: python test_portfolio_accounting.py (small, hand-calculated accounting cases)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
import numpy as np
import pandas as pd
import p053.portfolio_accounting as accounting
from p053.portfolio_accounting import account_month, _validate_month, winsorized_zscore


def data(rows):
    d = pd.DataFrame(rows, columns=["date", "PERMNO", "ret", "delist", "tradable"])
    d["date"] = pd.to_datetime(d.date)
    d["active"] = ~d.delist
    d["eligible"] = ~d.delist
    d["return_flag"] = np.where(d.ret.isna(), "MISSING", "NA")
    return d


def formation_panel(seed=0, n=120, months=15, days=3):
    """Synthetic read_months output: n securities, `days` trading days per month."""
    rng = np.random.default_rng(seed)
    cap, rows = rng.lognormal(10, 1, n), []
    for month in pd.period_range("2010-01", periods=months, freq="M"):
        for day in pd.bdate_range(month.start_time, month.end_time)[:days]:
            ret = rng.normal(0, .03, n)
            cap = cap * (1 + ret)
            rows.append(pd.DataFrame({"PERMNO": np.arange(n) + 10001, "date": day, "ret": ret, "cap": cap,
                                      "exchange": "N", "eligible": True, "delist": False, "active": True,
                                      "return_flag": "NA"}))
    d = pd.concat(rows, ignore_index=True)
    d["exchange"] = d.exchange.astype("category")
    d["tradable"] = d.active & d.cap.gt(0) & d.ret.notna() & ~d.delist
    return d


def form(d, info_lag):
    """form_targets on a synthetic panel (read_months replaced, so no Parquet file is needed)."""
    original = accounting.read_months
    accounting.read_months = lambda path, start, end: (
        (m, _validate_month(g)) for m, g in d.groupby(d.date.dt.to_period("M"), sort=True))
    try:
        return accounting.form_targets("unused", None, None, info_lag=info_lag)
    finally:
        accounting.read_months = original


def check_info_lag():
    """Weights/eligibility use the close of T - 1; day T only checks that a security can be bought."""
    d = formation_panel()
    month = d.date.dt.to_period("M")
    holding = month.max()                                   # last holding month t
    t_day = d.loc[month.eq(holding - 1), "date"].max()      # T: last trading day of t-1
    days = pd.DatetimeIndex(np.sort(d.date.unique()))
    t_minus_1 = days[days.get_loc(t_day) - 1]               # T - 1
    same_close = form(d, 0)[0]
    lagged = form(d, 1)[0]
    cap_t = d.loc[d.date.eq(t_day)].set_index("PERMNO").cap
    cap_t1 = d.loc[d.date.eq(t_minus_1)].set_index("PERMNO").cap
    for k in (1, 10):
        assert np.allclose(same_close[(holding, k)], cap_t[same_close[(holding, k)].index])   # same close
        assert np.allclose(lagged[(holding, k)], cap_t1[lagged[(holding, k)].index])          # one day earlier
    # Any change to caps and returns on day T leaves the lagged portfolio unchanged ...
    shocked = d.copy()
    on_t = shocked.date.eq(t_day)
    shocked.loc[on_t, "cap"] *= np.random.default_rng(1).uniform(.2, 5, on_t.sum())
    shocked.loc[on_t, "ret"] = np.random.default_rng(2).normal(0, .2, on_t.sum())
    after = form(shocked, 1)[0]
    assert all(after[(holding, k)].equals(lagged[(holding, k)]) for k in range(1, 11))
    # ... but a winner that cannot be bought on day T (halted or delisting) is dropped.
    winner = lagged[(holding, 10)].index[0]
    halted = d.copy()
    halted.loc[halted.date.eq(t_day) & halted.PERMNO.eq(winner), ["active", "tradable"]] = False
    assert winner not in pd.concat([form(halted, 1)[0][(holding, k)] for k in range(1, 11)]).index
    for bad in (-1, 1.5, True):
        try:
            accounting.form_targets("unused", None, None, info_lag=bad)
            raise AssertionError(f"info_lag={bad!r} was accepted")
        except ValueError:
            pass


def main():
    cap = pd.Series({1: 50., 2: 50.})
    d = data([("2020-01-02", 1, np.nan, False, False), ("2020-01-02", 2, .1, False, True)])
    daily, sm, carry, ledger, _, _ = account_month(d, cap)
    assert np.isclose(daily.ret.iloc[0], .05)  # Missing half stays in the denominator.
    assert np.isclose(carry[1], .5/1.05)
    assert np.isclose(ledger.security_close.sum(), 1.05)

    d = data([("2020-01-02", 1, -.5, True, False), ("2020-01-02", 2, 0., False, True),
              ("2020-01-03", 2, .1, False, True)])
    daily, sm, carry, ledger, events, _ = account_month(d, cap)
    assert np.allclose(daily.ret, [-.25, .05/.75])
    assert np.isclose(sm["monthly_return"], -.2)
    assert np.isclose(daily.cash_value.iloc[-1], .25)  # Terminal cash earns zero; not reinvested.
    assert len(events) == 1 and events.fails_formation_type_filter.all()
    assert 1 not in carry
    assert abs(sm["reconciliation_error"]) < 1e-12

    d = data([("2020-01-02", 1, np.nan, True, False), ("2020-01-02", 2, 0., False, True)])
    base = account_month(d, cap, missing_terminal_return=0.)
    stress = account_month(d, cap, missing_terminal_return=-1.)
    assert np.isclose(base[1]["monthly_return"], 0.)
    assert np.isclose(stress[1]["monthly_return"], -.5)
    assert base[1]["missing_terminal_events"] == 1

    # Unknown mark at month-end carries into next month, even if absent from the new target.
    jan = data([("2020-01-31", 1, np.nan, False, False), ("2020-01-31", 2, 0., False, True)])
    held = account_month(jan, cap)[2]
    feb = data([("2020-02-03", 1, -.8, True, False), ("2020-02-03", 3, .1, False, True)])
    daily, sm, carry, ledger, events, _ = account_month(feb, pd.Series({3: 100.}), held)
    assert np.isclose(daily.ret.iloc[0], -.35)
    assert np.isclose(events.security_open.iloc[0], .5)
    assert np.isclose(ledger.loc[ledger.PERMNO.eq(3), "month_start_weight"].iloc[0], .5)
    assert not carry

    # A security with no row at all still has a value and is retained.
    absent = data([("2020-01-31", 2, .1, False, True)])
    daily, _, carry, ledger, _, _ = account_month(absent, cap)
    assert np.isclose(daily.ret.iloc[0], .05) and 1 in carry
    assert not ledger.loc[ledger.PERMNO.eq(1), "row_present"].iloc[0]

    # Total loss must not create new capital or NaN returns on subsequent dates.
    loss = data([("2020-01-02", 1, -1., True, False), ("2020-01-03", 2, .1, False, True)])
    result = account_month(loss, pd.Series({1: 1.}))
    assert np.allclose(result[0].ret, [-1., 0.]) and result[-1]
    future = account_month(absent, pd.Series({2: 1.}), exhausted=True)
    assert future[0].nav_close.iloc[-1] == 0

    # Prefix consistency: later observations cannot alter earlier holdings or returns.
    full = data([("2020-01-02", 1, .1, False, True), ("2020-01-02", 2, -.1, False, True),
                 ("2020-01-03", 1, -.2, True, False), ("2020-01-03", 2, .3, False, True)])
    first = account_month(full.iloc[:2], cap)[0]
    second = account_month(full, cap)[0]
    assert np.allclose(first.ret, second.ret.iloc[:1])
    try:
        _validate_month(pd.concat([full, full.iloc[:1]]))
        raise AssertionError("Duplicate source records were accepted")
    except ValueError:
        pass
    # Winsorize at the cross-sectional quantiles, then standardize with ddof=0 (hand-calculated).
    signal = pd.Series([-.5, 0., .1, .2, 3.], index=[1, 2, 3, 4, 5])
    winsor, z = winsorized_zscore(signal, (.25, .75))
    assert np.allclose(winsor, [0., 0., .1, .2, .2])          # 25%/75% quantiles are 0 and 0.2
    assert np.allclose(z, np.array([-1, -1, 0, 1, 1]) * .1 / np.sqrt(.008))
    assert np.isclose(z.mean(), 0) and np.isclose(z.std(ddof=0), 1)
    assert winsorized_zscore(pd.Series([.3, .3, .3]))[1].isna().all()   # no dispersion: no z-score
    check_info_lag()
    print("PASS: missing marks, terminal cash, recovery sensitivity, cross-month carry, absent rows, total loss, prefix timing, duplicate rejection, winsorized z-score, one-day information lag.")


if __name__ == "__main__":
    main()
