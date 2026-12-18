"""Hand cases and real-data reproduction for the exploratory ADV sensitivity."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
import numpy as np
import pandas as pd
from p053 import execution_analysis as ea


def main():
    # Equal orders: 95% of dollars reaches the same q/ADV threshold.
    q, adv = np.array([.5, .5]), np.array([1_000_000., 1_000_000.])
    assert np.isclose(ea.capacity_dollars(q, adv, .1, 1), 200_000)
    assert np.isclose(ea.capacity_dollars(q, adv, .2, 1), 400_000)
    assert np.isclose(ea.capacity_dollars(q, adv, .05, 5), 500_000)
    # Missing liquidity cannot disappear from the denominator or the tail.
    assert ea.capacity_dollars([.94, .06], [1e6, np.nan], .1, 1) == 0
    assert np.isfinite(ea.capacity_dollars([.96, .04], [1e6, np.nan], .1, 1))
    assert np.isclose(ea.capacity_dollars([0., .5], [np.nan, 1e6], .1, 1), 200_000)
    try:
        ea.capacity_dollars(q, adv, 0, 1)
        raise AssertionError("Invalid participation accepted")
    except ValueError:
        pass
    _, _, table = ea.capacity_sensitivity()
    focus = pd.read_excel(ea.OUT / "I_summary.xlsx", sheet_name="capacity_candidates", index_col=0).loc[ea.FOCUS]
    index = table.set_index(["participation", "execution_days"])
    for days, field in [(1, "capacity low ($M, 1-day trading)"), (5, "capacity high ($M, 5-day trading)")]:
        assert abs(index.loc[(.1, days), "strategy_capacity_M"] - focus[field]) < 1e-8
    for days in ea.HORIZONS:
        values = [index.loc[(p, days), "strategy_capacity_M"] for p in ea.PARTICIPATIONS]
        assert np.allclose(np.array(values) / values[1], [.5, 1, 2])
    for participation in ea.PARTICIPATIONS:
        values = [index.loc[(participation, d), "strategy_capacity_M"] for d in ea.HORIZONS]
        assert np.allclose(np.array(values) / values[0], [1, 3, 5])
    print("PASS: hand capacity thresholds, missing-liquidity tail, valid arguments, exact I reproduction, "
          "5/10/20% sensitivity and 1/3/5-day scaling. Results are exploratory and mechanical under fixed ADV.")


if __name__ == "__main__":
    main()
