"""Meaningful arithmetic, timing, netting and real-data execution-cost checks."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
import numpy as np
import pandas as pd
from p053 import execution_analysis as ea


def test_arithmetic():
    q, adv, sigma = np.array([100_000.]), np.array([1_000_000.]), np.array([.02])
    linear1, impact1, _, _ = ea.equal_child_cost(q, adv, sigma, 1)
    linear5, impact5, _, _ = ea.equal_child_cost(q, adv, sigma, 5)
    assert np.isclose(linear1.item(), 100)
    assert np.isclose(impact1.item(), 100_000 * .5 * .02 * np.sqrt(.1))
    assert np.isclose(impact5.item(), impact1.item() / np.sqrt(5))
    assert np.allclose(linear1, linear5)
    for days in [1, 3, 5]:
        linear, impact, _, _ = ea.equal_child_cost(q, adv, sigma, days, impact_coefficient=0)
        assert linear.item() == 100 and impact.item() == 0
    _, _, _, valid = ea.equal_child_cost([100., 100.], [0., np.nan], [.02, .02], 1)
    assert not valid.any()
    # A stock moving from winner to loser needs two half-leg trades.
    orders = ea.net_stock_orders(pd.Series({10: .5}), pd.Series({20: .5}),
                                pd.Series({20: .5}), pd.Series({30: .5}), 1., 1.)
    assert np.allclose(orders.reindex([10, 20, 30]), [.5, -1., .5])
    # Unchanged drifted portfolios at unchanged exposure require no orders.
    a, b = pd.Series({1: .4, 2: .6}), pd.Series({3: 1.})
    assert ea.net_stock_orders(a, b, a, b, .5, .5).eq(0).all()


def test_liquidity_timing():
    d = pd.DataFrame({"PERMNO": [1] * 6, "DlyCalDt": pd.to_datetime([
        "2020-01-02", "2020-01-03", "2020-01-06", "2020-02-03", "2020-02-04", "2020-02-05"]),
        "DlyRet": [.01, -.01, .02, .5, -.4, .2], "DlyPrcVol": [100., 200., 300., 500., 600., 700.]})
    whole = ea.liquidity_from_batches([d], min_obs=2)
    split = ea.liquidity_from_batches([d.iloc[:2], d.iloc[2:]], min_obs=2)
    assert np.allclose(whole[["adv", "sigma_daily"]], split[["adv", "sigma_daily"]])
    january = whole[whole.ym.eq("2020-01")].iloc[0]
    assert np.isclose(january.adv, 200)
    assert np.isclose(january.sigma_daily, np.std([.01, -.01, .02], ddof=1))
    changed = d.copy()
    changed.loc[changed.DlyCalDt.ge("2020-02-01"), ["DlyRet", "DlyPrcVol"]] = [.9, 1e9]
    perturbed = ea.liquidity_from_batches([changed], min_obs=2)
    assert np.allclose(whole.loc[whole.ym.eq("2020-01"), ["adv", "sigma_daily"]],
                       perturbed.loc[perturbed.ym.eq("2020-01"), ["adv", "sigma_daily"]])


def test_real_results():
    orders = pd.read_csv(ea.OUT / "K_execution_orders.csv", parse_dates=["decision_date"])
    assert (orders.liquidity_month < orders.execution_month).all()
    assert orders.decision_date.dt.to_period("M").astype(str).eq(orders.liquidity_month).all()
    assert not orders.duplicated(["execution_month", "PERMNO"]).any()
    results = pd.read_csv(ea.OUT / "K_execution_cost_sensitivity.csv")
    assert len(results) == 216
    keys = ["period", "aum_M", "participation_limit", "impact_coefficient"]
    for _, group in results.groupby(keys):
        g = group.sort_values("execution_days")
        assert np.allclose(g.common_feasible_basket_pct, g.common_feasible_basket_pct.iloc[0])
        assert np.allclose(g.annual_linear_cost_bps_AUM_priced, g.annual_linear_cost_bps_AUM_priced.iloc[0])
        assert (np.diff(g.complete_orders_within_limit_pct) >= -1e-10).all()
        if g.impact_coefficient.iloc[0] == 0:
            assert np.allclose(g.annual_total_cost_bps_AUM_priced, g.annual_total_cost_bps_AUM_priced.iloc[0])
        else:
            assert (np.diff(g.annual_temporary_impact_bps_AUM_priced) <= 1e-10).all()
        assert g.priced_order_dollars_pct.between(0, 100 + 1e-9).all()
        assert g.complete_orders_within_limit_pct.le(g.priced_order_dollars_pct + 1e-9).all()


def main():
    test_arithmetic()
    test_liquidity_timing()
    test_real_results()
    print("PASS: independently calculated costs, conserved linear fees, no artificial zero-impact savings, "
          "cross-leg order netting, batch-invariant liquidity, future perturbation, "
          "prior-month inputs, common comparison basket and real-data feasibility bounds.")


if __name__ == "__main__":
    main()
