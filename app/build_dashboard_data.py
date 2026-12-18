"""Build a small presentation bundle from existing results; never rerun research notebooks."""
from pathlib import Path
import json, hashlib, os, sys
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from p053.paths import RESULTS, DATA as INPUT_DATA
OUT=ROOT/'app/data' 
OUT.mkdir(exist_ok=True)
for variable, folder in [('MPLCONFIGDIR','matplotlib'),('IPYTHONDIR','ipython'),('NUMBA_CACHE_DIR','numba')]:
 location=ROOT/'.runtime'/folder
 location.mkdir(parents=True,exist_ok=True)
 os.environ.setdefault(variable,str(location))
# Reuse only notebook I's existing input/ledger cells, stopping before inference or exports.
nb=next((ROOT/'notebooks').glob('09*'))
n=json.loads(nb.read_text(encoding='utf-8'))
ns={}
sys.path.insert(0,str(ROOT/'src'))
old=Path.cwd()
try:
 os.chdir(ROOT/'notebooks')
 for c in n['cells']:
  if c['cell_type']!='code': continue
  s=''.join(c['source'])
  if 'L = {k: legs(*v)' in s:
   s=s.split('L = {k: legs(*v)')[0]+'L = {k: legs(*v) for k, v in CAND.items()}\n'
   exec(compile(s,str(nb),'exec'),ns);break
  exec(compile(s,str(nb),'exec'),ns)
finally: os.chdir(old)
ledgers=ns['L']
expected=pd.read_csv(RESULTS/'I_net_returns_daily.csv',index_col=0,parse_dates=True)
assert set(ledgers) == set(expected.columns), 'Candidate family differs between ledger and saved results'
errors={}
for name,d in ledgers.items():
 if not d.index.equals(expected.index): raise ValueError(('Calendar differs',name))
 if not np.array_equal(np.isfinite(d.net),np.isfinite(expected[name])): raise ValueError(('Missing-return pattern differs',name))
 errors[name]=float((d.net-expected[name]).abs().max())
 if errors[name]>1e-10: raise ValueError((name,errors[name]))
# Long panel supports exact original-ledger cost replay, not a new signal backtest.
panel=pd.concat(ledgers,names=['strategy','date']).reset_index()
panel.to_parquet(OUT/'ledger.parquet',index=False)
(OUT/'selection_metadata.json').write_bytes((RESULTS/'I_selection_metadata.json').read_bytes())
tables={}
for file in ['I_summary.xlsx','E_summary.xlsx','G_summary.xlsx','H_summary.xlsx','F_summary.xlsx','B2_summary.xlsx','C_summary.xlsx','D_summary.xlsx']:
 for sheet,d in pd.read_excel(RESULTS/file,sheet_name=None,index_col=0).items():
  if sheet=='qmmm_scenarios':
   d=pd.read_excel(RESULTS/file,sheet_name=sheet,header=[0,1],index_col=0)
   d.columns=[' · '.join(c) for c in d.columns]
  tables[file+':'+sheet]=json.loads(d.to_json(orient='split',default_handler=str))
(OUT/'tables.json').write_text(json.dumps(tables,indent=1),encoding='utf-8')
for name in ['J_by_state.csv','J_gain_change.csv','J_sharpe_by_period.csv','K_execution_cost_sensitivity.csv','K_capacity_sensitivity.csv','A_author_comparison_12_2.csv','A_figure_summary_monthly_12_2.csv']:
 pd.read_csv(RESULTS/name).to_csv(OUT/name,index=False)
for name in ['auc','walk_forward','position_rules']:
 (OUT/f'ns_{name}.csv').write_bytes((RESULTS/'new_signals'/f'{name}.csv').read_bytes())
for sub,name in [('news','news_auc.csv'),('news','news_walk_forward.csv'),('news','news_position_rules.csv'),('turnover','turnover_control.csv')]:
 (OUT/name).write_bytes((RESULTS/sub/name).read_bytes())
for name in ['execution_lag.csv','quintiles_vs_deciles.csv','skewt_lookback.csv']:
 (OUT/name).write_bytes((RESULTS/'mt_followups'/name).read_bytes())
(OUT/'D_oos_performance.csv').write_bytes((RESULTS/'exploratory_skewt_repair/D_oos_performance.csv').read_bytes())
for name in ['validation_status.json','key_metric_comparison.csv']:
 source=RESULTS/'validation'/name
 if source.is_file(): (OUT/name).write_bytes(source.read_bytes())
 elif name.endswith('.json'):
  (OUT/name).write_text(json.dumps({'status':'NOT_RUN','note':'Run validate_all.py to generate the separate audit snapshot.'}),encoding='utf-8')
 else:
  pd.DataFrame(columns=['table','strategy','metric','baseline','integrated','change','within_1e-8']).to_csv(OUT/name,index=False)
files=[nb,ROOT/'src/p053/strategy_core.py',ROOT/'src/p053/value_momentum.py',ROOT/'src/p053/final_comparison.py',
       RESULTS/'I_selection_metadata.json',RESULTS/'H_m3_monthly_extended.csv',
       INPUT_DATA/'aqr_hml_devil_daily.xlsx',RESULTS/'I_net_returns_daily.csv']+[p for p in RESULTS.glob('*summary.xlsx') if not p.name.startswith('._')]
manifest={'built_utc':pd.Timestamp.now(tz='UTC').isoformat(),'ledger_max_abs_error':max(errors.values()),'sources':{(str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else 'external/'+p.name):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('Verified ledger replay:',max(errors.values()),'; rows:',len(panel))
