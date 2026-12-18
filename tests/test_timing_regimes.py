"""Run: python test_timing_regimes.py (hand-calculated cases; real-data checks if the B2/C tables exist)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
from pathlib import Path

import numpy as np
import pandas as pd

from p053 import timing_regimes as tr

INPUT = RESULTS  # Folder holding B2_strategies_daily.csv and C_skewt_daily.csv.


def test_compound_and_drawdown():
    d = pd.Series([0.10, -0.10, 0.05, np.nan], index=pd.to_datetime(["2020-01-02", "2020-01-31", "2020-02-03", "2020-03-02"]))
    m = tr.compound(d)
    assert np.isclose(m.iloc[0], 1.1 * 0.9 - 1) and np.isclose(m.iloc[1], 0.05)
    assert np.isnan(m.iloc[2])                                    # an all-missing month stays missing
    # Drawdown counts a first-day loss from the initial value of 1.
    p = tr.perf(pd.Series([-0.2, 0.1, 0.1]), ann=1)
    assert np.isclose(p["Max drawdown %"], 20.0)


def test_states():
    m = pd.DataFrame({"mkt_excess": [0.02, -0.03, 0.04, 0.0], "bear": [0, 1, 1, 1]},
                     index=pd.period_range("2020-01", periods=4, freq="M").to_timestamp("M"))
    assert list(tr.market_states(m)) == ["Bull", "Bear, falling", "Rebound", "Bear, falling"]
    # The bear flag of a month is the indicator on its first trading day (known before the month starts).
    idx = pd.to_datetime(["2020-01-02", "2020-01-31", "2020-02-03", "2020-02-28"])
    market = pd.DataFrame({"WML": 0.0, "mkt_excess": [0.01, 0.01, -0.01, -0.01], "rf": 0.0,
                           "Ib_bear": [0, 1, 1, 0]}, index=idx)
    r = pd.DataFrame({s: 0.0 for s in tr.STRATS}, index=idx)
    _, _, mm = tr.monthly_inputs(r, r, market)
    assert list(mm["bear"]) == [0, 1]
    assert np.isclose(mm["mkt_excess"].iloc[0], 1.01 ** 2 - 1)
    # Period x state table: differences by hand, shares add to 100% within the period.
    monthly = pd.DataFrame({s: [0.01, 0.02, -0.03, 0.00] for s in tr.STRATS}, index=m.index)
    monthly["DM2016"] = [0.02, 0.00, 0.01, 0.00]
    t = tr.period_state_table(monthly, tr.market_states(m), {"all": ("2020-01", "2020-04")})
    assert np.allclose(t["Difference %/month"], [1.0, -1.0, 4.0])      # Bull: +1; falling: (-2+0)/2; rebound: +4
    assert np.isclose(t["Share of period's difference %"].sum(), 100)


def test_newey_west():
    x = np.array([1.0, 2.0, 0.5, 3.0, -1.0, 2.5])
    simple = x.mean() / (x.std(ddof=0) / np.sqrt(len(x)))
    assert np.isclose(tr.newey_west_t(x, lags=0), simple)


def test_held_weights_across_month_end():
    dates = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-03", "2020-02-04"])
    weights = pd.DataFrame({"DM2016": [0.9, 0.2, 0.5, 0.7]}, index=dates)
    days = dates[1:]
    returns = pd.DataFrame({"DM2016": 0.0}, index=days)
    market = pd.DataFrame({"mkt_excess": 0.0, "rf": 0.0, "Ib_bear": 0}, index=days)
    _, avg, _ = tr.monthly_inputs(returns, weights, market)
    assert np.allclose(avg["DM2016"], [0.9, (0.2 + 0.5) / 2])


def test_gain_change_and_sweep():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2000-01-03", periods=2520)
    wml = pd.Series(rng.normal(0.0004, 0.01, len(idx)), index=idx)
    # A timing rule that equals WML plus a positive drift in the first half only: its gain must fall.
    timing = wml + np.where(idx < "2005-01-01", 0.0004, 0.0)
    out = tr.gain_change(timing, wml, ("2000", "2004"), ("2005", "2009"), reps=200)
    assert out["Gain before"] > 0.5 and abs(out["Gain after"]) < 1e-12 and out["Change"] < 0
    assert out["CI low"] <= out["Change"] <= out["CI high"]
    # The sweep at a split year equals the gain change computed directly.
    returns = pd.DataFrame({s: wml for s in tr.STRATS})
    returns["DM2016"] = timing
    sw = tr.split_sweep(returns, [2005])
    assert np.isclose(sw.loc[2005, "DM2016"], out["Change"]) and np.isclose(sw.loc[2005, "BS2015"], 0)
    assert tr.gain_draws(timing, wml, reps=10, seed=3).shape == (10,)
    assert np.allclose(tr.gain_draws(timing, wml, reps=10, seed=3, batch=3), tr.gain_draws(timing, wml, reps=10, seed=3))


def test_real_data():
    b2, c = INPUT / "B2_strategies_daily.csv", INPUT / "C_skewt_daily.csv"
    if not (b2.exists() and c.exists()):
        print("SKIP: real-data checks (B2/C tables not found)")
        return
    returns, weights, market = tr.load_inputs(b2, c)
    # Stored real-time returns are yesterday's weight times today's WML return (no look-ahead).
    implied = weights.shift(1).mul(market["WML"], axis=0).iloc[1:]
    assert np.allclose(implied, returns.iloc[1:], atol=1e-12)
    assert returns.index.min() >= pd.Timestamp("1935-01-01")
    assert ((weights >= -2 - 1e-12) & (weights <= 4 + 1e-12)).all().all()   # real-time position limits


def main():
    test_compound_and_drawdown()
    test_states()
    test_held_weights_across_month_end()
    test_newey_west()
    test_gain_change_and_sweep()
    test_real_data()
    print("PASS: compounding, drawdown, ex-ante states, Newey-West, gain change and split sweep, real-data timing.")


if __name__ == "__main__":
    main()
