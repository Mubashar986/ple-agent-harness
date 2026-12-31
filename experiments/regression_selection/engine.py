"""Bounded real-data regression tools. No test results until selection frozen."""
import argparse,json,hashlib,os,csv,math
from pathlib import Path
import pandas as pd,numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor,HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
P=Path(__file__).resolve().parent
FEATURES=['AT','V','AP','RH']
METHODS={'mean':lambda:DummyRegressor(strategy='mean'),'ols':LinearRegression,
 'rf':lambda:RandomForestRegressor(n_estimators=100,min_samples_leaf=2,n_jobs=2,random_state=13),
 'hgb':lambda:HistGradientBoostingRegressor(max_iter=200,l2_regularization=1,random_state=13)}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load():
 p=P/'sources/data.csv'
 assert sha(p)=='7c2d7538bedd8b6be9843c5495694f85a1779f194b5ed8fff1d55aa17f2cad5f'
 d=pd.read_csv(p)
 assert len(d)==9568 and d.groupby(FEATURES).split.nunique().max()==1
 return d
def metrics(y,p):
 r=np.asarray(y)-np.asarray(p)
 return {'mae_mw':round(float(np.abs(r).mean()),6),'rmse_mw':round(float(np.sqrt((r*r).mean())),6)}
def save_once(path,obj):
 with path.open('x') as f:json.dump(obj,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 return sha(path)
def dispatch(t,a,run):
 d=load()
 if t=='inspect' and a=={}:
  return {'rows':len(d),'split_counts':d.split.value_counts().to_dict(),'features':FEATURES,'target':'PE (MW)','methods':list(METHODS),'selection':'lowest validation RMSE, lexical tie'}
 if t=='fit_candidate' and set(a)=={'method'} and a['method'] in METHODS:
  m=a['method']; f=run/(m+'_validation.json')
  if f.exists():return json.loads(f.read_text())
  if (run/'selection.json').exists():raise ValueError('selection already frozen')
  train=d[d.split=='train'];val=d[d.split=='validation']
  with threadpool_limits(limits=2):
   model=METHODS[m]().fit(train[FEATURES],train.PE)
   pred=model.predict(val[FEATURES])
  out={'method':m,'validation_rows':len(val),**metrics(val.PE,pred)}
  pd.DataFrame({'row_id':val.row_id,'prediction':pred}).to_csv(run/(m+'_validation_predictions.csv'),index=False)
  save_once(f,out);return out
 if t=='select_and_test' and set(a)=={'method'} and a['method'] in METHODS:
  m=a['method'];sel=run/'selection.json'
  if sel.exists():raise ValueError('selection already frozen; cannot test again')
  if not all((run/(k+'_validation.json')).exists() for k in METHODS):raise ValueError('all four candidates required')
  vals={k:json.loads((run/(k+'_validation.json')).read_text()) for k in METHODS}
  save_once(sel,{'chosen':m,'validation_results':vals})
  dev=d[d.split!='test'];test=d[d.split=='test']
  with threadpool_limits(limits=2):
   p=METHODS[m]().fit(dev[FEATURES],dev.PE).predict(test[FEATURES]);base=METHODS['mean']().fit(dev[FEATURES],dev.PE).predict(test[FEATURES])
  pd.DataFrame({'row_id':test.row_id,'selected_prediction':p,'mean_prediction':base}).to_csv(run/'test_predictions.csv',index=False)
  out={'selected':m,'test_rows':len(test),'selected_test':metrics(test.PE,p),'mean_test':metrics(test.PE,base),'selection_sha256':sha(sel)}
  save_once(run/'test_receipt.json',out);return out
 if t=='write_report' and set(a)=={'report'} and isinstance(a['report'],dict):
  if not (run/'test_receipt.json').exists():raise ValueError('test receipt required')
  f=run/'report.json'
  if len(json.dumps(a['report']))>20000:raise ValueError('report too large')
  h=save_once(f,a['report'])
  assert json.loads(f.read_text())==a['report']
  return {'file':'report.json','sha256':h,'size_bytes':f.stat().st_size,'verified_readback':True}
 raise ValueError('invalid tool or arguments')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--request',required=True,type=Path);p.add_argument('--run-dir',required=True,type=Path);a=p.parse_args()
 a.run_dir.mkdir(parents=True,exist_ok=True)
 actions=json.loads(a.request.read_text());assert isinstance(actions,list) and 1<=len(actions)<=4
 result=[]
 for call in actions:
  try:
   if set(call)!={'tool','args'} or not isinstance(call['args'],dict):raise ValueError('invalid action')
   result.append({'action':call,'result':dispatch(call['tool'],call['args'],a.run_dir)})
  except (ValueError,TypeError,KeyError,OSError) as e:result.append({'action':call,'error':str(e)})
 with (a.run_dir/'receipts.jsonl').open('a') as f:
  for x in result:f.write(json.dumps(x)+'\n')
 print(json.dumps(result,indent=2))
