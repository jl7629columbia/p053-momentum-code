"""Tests for momentum_figures.py.

Run: python test_momentum_figures.py (a few seconds).

A synthetic market is pushed through notebook A's own account_month(), so the test ledger has the
real schema and accounting (missing marks, delisting with and without a terminal return, carried
positions). The figure module must then (1) rebuild every decile return from the stock rows,
(2) reproduce stock returns computed independently from the raw data, (3) match direct pandas
correlations for IC, and (4) treat post-delisting months as cash in the horizon analysis.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from p053 import momentum_figures as mf
from p053.portfolio_accounting import account_month, winsorized_zscore

# =============================================================================
# Parameters
# =============================================================================

SEED = 7  # Random seed of the synthetic market.
N_STOCKS = 60  # Synthetic cross-section.
DATE_FROM, DATE_TO = "2020-01-01", "2020-04-30"  # Four holding months.
TOLERANCE = 1e-12  # Numerical tolerance of every comparison.

rng = np.random.default_rng(SEED)
dates = pd.bdate_range(DATE_FROM, DATE_TO)
rows = []
for p in range(1, N_STOCKS + 1):
    for d in dates:
        rows.append({"PERMNO": p, "date": d, "ret": rng.normal(0.0005 * (p % 7), 0.02),
                     "active": True, "delist": False, "cap": 100.0 + p})
raw = pd.DataFrame(rows)
# Stock 5: missing return in February. Stock 7: delisted 2020-02-14 with a -30% terminal return.
# Stock 9: delisted 2020-03-10 with a missing terminal return. Stock 11: suspended over the end of
# February (no rows 2020-02-25 .. 2020-03-04), so it is carried into March.
raw.loc[(raw.PERMNO == 5) & (raw.date == "2020-02-05"), "ret"] = np.nan
raw.loc[(raw.PERMNO == 7) & (raw.date == "2020-02-14"), ["ret", "delist"]] = [-0.30, True]
raw = raw.loc[~((raw.PERMNO == 7) & (raw.date > "2020-02-14"))]
raw.loc[(raw.PERMNO == 9) & (raw.date == "2020-03-10"), ["ret", "delist"]] = [np.nan, True]
raw = raw.loc[~((raw.PERMNO == 9) & (raw.date > "2020-03-10"))]
raw = raw.loc[~((raw.PERMNO == 11) & raw.date.between("2020-02-25", "2020-03-04"))]
raw["tradable"] = raw.active & raw.cap.gt(0) & raw.ret.notna() & ~raw.delist
raw["eligible"] = True
raw["return_flag"] = "NA"
raw = raw.sort_values(["date", "PERMNO"]).reset_index(drop=True)


def run():
    tmp = Path(tempfile.mkdtemp())
    months = pd.period_range(DATE_FROM, DATE_TO, freq="M")
    formation, dec_rows, ledgers = [], [], {}
    carry = {k: {} for k in range(1, 11)}
    for month in months:
        frame = raw.loc[raw.date.dt.to_period("M") == month]
        # Formation: all stocks alive and tradable at the end of the previous month (here: random signal).
        ids = sorted(frame.PERMNO.unique())          # stocks with records in the holding month
        mom = pd.Series(rng.normal(0, 0.3, len(ids)), index=ids)
        winsor, z_score = winsorized_zscore(mom)
        ranks = mom.rank(method="first")
        dec = ((ranks - 1) * 10 // len(ids) + 1).astype(int)
        month_ledger = []
        for k in range(1, 11):
            members = dec.index[dec == k]
            target = pd.Series(100.0 + members.to_numpy(), index=members)
            dd, sm, carry[k], ledger, ev, dead = account_month(frame, target, carry[k], 0.0, False)
            month_ledger.append(ledger.assign(dec10=np.int8(k)))
            dec_rows.append({"date": month.to_timestamp(how="end").normalize(), "dec10": k, "qsize": len(members),
                             "totme": 0.0, "mmret": sm["monthly_return"]})
            formation += [{"month": str(month), "formation_month": str(month - 1), "PERMNO": int(p), "dec10": k,
                           "formation_cap": 0.0, "momentum": float(mom[p]),
                           "momentum_winsor": float(winsor[p]), "z_score": float(z_score[p])} for p in members]
        ledgers[month] = pd.concat(month_ledger, ignore_index=True)
    pd.DataFrame(formation).to_csv(tmp / "A_formation_holdings_T.csv", index=False)
    pd.DataFrame(dec_rows).to_csv(tmp / "A_deciles_monthly_T.csv", index=False)
    it = [(m, l[mf.LEDGER_COLUMNS]) for m, l in ledgers.items()]
    check = mf.build_ic_cache(out=tmp, tag="T", months_iter=it, verbose=False)
    return tmp, ledgers, check


def direct_stock_month(p, month):
    """Independent stock return: compound raw returns (missing = 0); after delisting, cash."""
    d = raw.loc[(raw.PERMNO == p) & (raw.date.dt.to_period("M") == month)]
    r = d.ret.copy()
    r[d.delist & r.isna()] = 0.0          # base case: last-mark recovery
    return float((1 + r.fillna(0.0)).prod() - 1)


def test_all():
    tmp, ledgers, check = run()
    assert check["max_decile_rebuild_error"] < TOLERANCE, check
    # Stock returns: ledger vs independent computation (stocks with rows in the month).
    for month, ledger in ledgers.items():
        monthly, daily, _ = mf.month_stock_returns(ledger)
        for p in [1, 5, 7, 9, 11, 20]:
            if p in monthly.index:
                assert abs(monthly.loc[p, "ret"] - direct_stock_month(p, month)) < TOLERANCE, (month, p)
    # Stock 7 delisted in February: terminal flag; stock 11 is carried into March.
    m2, _, _ = mf.month_stock_returns(ledgers[pd.Period("2020-02", "M")])
    assert bool(m2.loc[7, "terminal"]) and bool(m2.loc[9, "terminal"]) is False
    assert ledgers[pd.Period("2020-03", "M")].query("PERMNO == 11").carried_from_prior_month.any()
    # Monthly IC equals a direct pandas correlation.
    ic = pd.read_csv(tmp / "A_ic_monthly_T.csv")
    form = mf.formation_zscores(tmp, "T")
    for month, ledger in ledgers.items():
        monthly, _, _ = mf.month_stock_returns(ledger)
        z = form.loc[form.month == str(month)].set_index("PERMNO").z_score
        r = monthly.ret.reindex(z.index)
        ok = r.notna()
        expect = z[ok].corr(r[ok])
        got = ic.loc[ic.month == str(month), "ic"].item()
        assert abs(got - expect) < TOLERANCE, (month, got, expect)
        exp_rank = z[ok].corr(r[ok], method="spearman")
        assert abs(ic.loc[ic.month == str(month), "rank_ic"].item() - exp_rank) < TOLERANCE
    # Daily IC on one day equals a direct correlation.
    icd = pd.read_csv(tmp / "A_ic_daily_T.csv", parse_dates=["date"]).set_index("date")
    month = pd.Period("2020-02", "M")
    _, daily, _ = mf.month_stock_returns(ledgers[month])
    z = form.loc[form.month == str(month)].set_index("PERMNO").z_score
    day = daily.index[10]
    r = daily.loc[day].reindex(z.index)
    ok = r.notna()
    assert abs(icd.loc[day, "ic"] - z[ok].corr(r[ok])) < TOLERANCE
    assert abs(icd.loc[day, "rank_ic"] - z[ok].corr(r[ok], method="spearman")) < TOLERANCE
    # Horizon 1 equals the monthly IC; horizon 3 from January: stock 7 earns 0 after its delisting.
    hc = pd.read_csv(tmp / "A_horizon_cohorts_monthly_T.csv")
    h1 = hc.loc[hc.horizon == 1].set_index("month").ic
    assert np.allclose(h1.loc[ic.month].to_numpy(), ic.ic.to_numpy(), atol=TOLERANCE)
    sm = pd.concat([mf.month_stock_returns(l)[0].reset_index().assign(month=m) for m, l in ledgers.items()])
    sm["month"] = pd.PeriodIndex(sm["month"], freq="M")
    ret = sm.pivot(index="month", columns="PERMNO", values="ret")
    jan = pd.Period("2020-01", "M")
    g7 = (1 + ret.loc[jan, 7]) * (1 + ret.loc[jan + 1, 7]) * 1.0 - 1       # March: cash
    z_jan = form.loc[form.month == "2020-01"].set_index("PERMNO")
    fwd = ((1 + ret.loc[jan:jan + 2].fillna(0.0)).prod() - 1).reindex(z_jan.index)
    assert abs(fwd[7] - g7) < TOLERANCE
    got3 = hc.loc[(hc.horizon == 3) & (hc.month == "2020-01")]
    assert got3.missing.item() == 0
    assert abs(got3.ic.item() - z_jan.z_score.corr(fwd)) < TOLERANCE
    print("all tests passed:", check)


if __name__ == "__main__":
    test_all()
