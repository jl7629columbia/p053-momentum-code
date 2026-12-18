"""Independent full-ledger checks after running A. Run from any directory."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
from pathlib import Path
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
OUT = RESULTS


def main():
    accounts = pd.read_csv(OUT / "A_deciles_daily_12_2.csv", parse_dates=["date"])
    accounts = accounts[accounts.scenario.eq("base")].set_index(["date", "dec10"])
    events = pd.read_csv(OUT / "A_held_delisting_events_12_2.csv", parse_dates=["date"])
    raw = pq.read_table(DATA / "USstock_daily_20050101_20260331.parquet",
                        columns=["PERMNO", "DlyCalDt", "DlyRet"], filters=[("DlyDelFlg", "=", "Y")]).to_pandas()
    raw["date"] = pd.to_datetime(raw.pop("DlyCalDt"))
    merged = events.merge(raw, on=["date", "PERMNO"], how="left", validate="one_to_one", indicator=True)
    assert merged._merge.eq("both").all()
    assert np.allclose(merged.raw_return, merged.DlyRet, equal_nan=True)
    known = merged.DlyRet.notna()
    assert np.allclose(merged.loc[known, "applied_return"], merged.loc[known, "DlyRet"])
    assert merged.loc[~known, "missing_terminal"].all()
    assert merged.loc[~known, "applied_return"].eq(0).all()
    assert np.allclose(events.security_close, 0)
    assert np.allclose(events.cash_close-events.cash_open,
                       events.security_open * (1 + events.applied_return))
    maximum = 0.0
    count = 0
    prior = {}
    carry_checked = 0
    ledger = pq.ParquetFile(OUT / "A_holdings_daily_12_2.parquet")
    # Writer emits one decile/month per row group, allowing bounded-memory checks.
    for j in range(ledger.num_row_groups):
        d = ledger.read_row_group(j).to_pandas()
        assert d.dec10.nunique() == 1 and d.date.dt.to_period("M").nunique() == 1
        k = int(d.dec10.iloc[0])
        assert not d.duplicated(["date", "PERMNO"]).any()
        assert np.allclose(d.pnl, d.security_close+d.cash_close-d.security_open-d.cash_open)
        assert np.allclose(d.pnl, d.security_open*d.applied_return)
        ordinary_missing = d.missing_mark & ~d.delist_event
        assert np.allclose(d.loc[ordinary_missing, "security_close"], d.loc[ordinary_missing, "security_open"])
        grouped = d.groupby("date")[["security_open", "security_close", "cash_open", "cash_close", "pnl"]].sum()
        ref = accounts.xs(k, level="dec10").loc[grouped.index]
        errors = np.r_[
            grouped.security_open+grouped.cash_open+ref.unallocated_cash-ref.nav_open,
            grouped.security_close+grouped.cash_close+ref.unallocated_cash-ref.nav_close,
            grouped.pnl-ref.ret*ref.nav_open,
        ]
        maximum = max(maximum, float(abs(errors).max()))
        assert abs(errors).max() < 1e-10
        first = d[d.date.eq(d.date.min())].set_index("PERMNO")
        carried = first[first.carried_from_prior_month]
        if len(carried):
            assert k in prior
            previous, previous_nav = prior[k]
            assert set(carried.index).issubset(previous.index)
            assert np.allclose(carried.month_start_weight,
                               previous.loc[carried.index, "security_close"]/previous_nav)
            carry_checked += len(carried)
        last = d[d.date.eq(d.date.max())].set_index("PERMNO")
        prior[k] = (last, ref.nav_close.iloc[-1])
        count += len(d)
    monthly = pd.read_csv(OUT / "A_reconciliation_12_2.csv", parse_dates=["date"])
    for scenario in ["base", "terminal_loss100"]:
        all_daily = pd.read_csv(OUT / "A_deciles_daily_12_2.csv", parse_dates=["date"])
        all_daily = all_daily[all_daily.scenario.eq(scenario)]
        compound = all_daily.assign(month=all_daily.date.dt.to_period("M"), gross=1+all_daily.ret)
        compound = compound.groupby(["month", "dec10"]).gross.prod()-1
        month = monthly[monthly.scenario.eq(scenario)].copy()
        month["month"] = month.date.dt.to_period("M")
        check = month.set_index(["month", "dec10"]).monthly_return
        assert np.allclose(check.sort_index(), compound.sort_index(), atol=1e-10, rtol=0)
    report = {"status": "PASS", "ledger_rows_verified": count,
              "maximum_account_reconstruction_error": maximum,
              "terminal_events_verified_against_raw_source": len(merged),
              "cross_month_carried_positions_verified": carry_checked,
              "monthly_reconciliations_verified": len(monthly),
              "checks": ["raw terminal-return matching", "single terminal cash transfer", "missing capital retained",
                         "daily securities plus cash equals portfolio assets", "cross-month capital continuity",
                         "all ten deciles, both recovery scenarios: daily/monthly equality"]}
    (OUT / "A_independent_ledger_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
