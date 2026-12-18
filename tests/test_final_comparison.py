"""Integration audit for the deliberately expanded final strategy family."""
import json
import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from p053.final_comparison import VALUE_MOMENTUM, ORIGINAL_CANDIDATES, replay_costs
from p053.paths import RESULTS


def main():
    out = RESULTS
    old = Path(os.environ.get('P053_PREVIOUS_RESULTS_DIR', ROOT/'provenance/selection15_20261206/before_14/results'))
    meta = json.loads((out/'I_selection_metadata.json').read_text(encoding='utf-8'))
    new = pd.read_csv(out/'I_net_returns_daily.csv',index_col=0,parse_dates=True)
    assert set(new) == set(ORIGINAL_CANDIDATES) | {VALUE_MOMENTUM}
    assert len(new.columns) == meta['candidate_count'] == 15
    has_archive = (old/'I_net_returns_daily.csv').is_file() and (old/'I_summary.xlsx').is_file()
    if has_archive:
        before = pd.read_csv(old/'I_net_returns_daily.csv',index_col=0,parse_dates=True)
        assert new.index.equals(before.index)
        assert set(before) == set(ORIGINAL_CANDIDATES)
        np.testing.assert_allclose(new[before.columns],before,atol=1e-12,rtol=0,equal_nan=True)
    common = new.loc['1935':'2023']
    assert common.shape == (23126,15) and np.isfinite(common).all().all()
    sig = pd.read_excel(out/'I_summary.xlsx',sheet_name='selection_bootstrap',index_col=0)
    if has_archive:
        old_sig = pd.read_excel(old/'I_summary.xlsx',sheet_name='selection_bootstrap',index_col=0)
    sharpe = common.mean()/common.std(ddof=1)*np.sqrt(252)
    np.testing.assert_allclose(sig.loc[sharpe.index,'net Sharpe'],sharpe,atol=1e-12,rtol=0)
    for block in (21,63,252):
        col = f'p adjusted ({block}d)'
        # Same seed, sample and original returns: expanding the maximum-statistic
        # family cannot make an old candidate's adjusted p-value smaller.
        valid=sig.loc[sig.index != 'WML constant 1x',col]
        assert valid.between(0,1).all()
        if has_archive:
            assert (sig.loc[before.columns,col].fillna(1) >= old_sig.loc[before.columns,col].fillna(1)-1e-12).all()
    passes=(sig['p adjusted (21d)'] < .05) & (sig['vs benchmark'] > 0) & (sig['max DD %'] <= sig.loc['WML constant 1x','max DD %'])
    ties=(sig['p vs best (21d)'] > .10) | (sig.index == meta['highest_net_sharpe'])
    np.testing.assert_array_equal(sig['passes rule 3'],passes)
    np.testing.assert_array_equal(sig['tie with best (rule 4)'],ties)
    eligible = sig[passes & ties]
    assert meta['selected'] == eligible['turnover x / yr'].idxmin()
    assert meta['highest_net_sharpe'] == sharpe.drop('WML constant 1x').idxmax()
    cap = pd.read_excel(out/'I_summary.xlsx',sheet_name='capacity_candidates',index_col=0)
    assert cap.loc[VALUE_MOMENTUM,['capacity low ($M, 1-day trading)','capacity high ($M, 5-day trading)']].isna().all()
    for sheet in ('sensitivity_1935-2023','sensitivity_2006-2026'):
        s = pd.read_excel(out/'I_summary.xlsx',sheet_name=sheet,index_col=0)
        assert VALUE_MOMENTUM in s.index and np.isfinite(s.loc[VALUE_MOMENTUM]).all()
    # Reprice both sleeves from exported holdings; base replay must agree with I.
    bundle = ROOT/'app/data/ledger.parquet'
    if bundle.is_file():
        panel = pd.read_parquet(bundle)
        assert set(panel.strategy) == set(new.columns)
        for name,x in panel.groupby('strategy',sort=False):
            x=x.set_index('date')
            np.testing.assert_allclose(replay_costs(x),new[name],atol=1e-10,rtol=0,equal_nan=True,err_msg=name)
    print('PASS: 15 candidates; 23,126 common days; Sharpe, selected rule, capacity boundary and available cost replay agree.')
    print('Optional original-14 archive check:', 'PASS (unchanged daily books and joint-bootstrap audit)' if has_archive else 'not supplied; not required for a source-only checkout')


if __name__ == '__main__':
    main()
