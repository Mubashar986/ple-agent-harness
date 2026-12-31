"""Independent file-level verification and held-label evaluation; no model training."""
from pathlib import Path
import json, math, sys
import numpy as np
import pandas as pd

def close(a,b): np.testing.assert_allclose(a,b,rtol=1e-10,atol=1e-10)
def validate(root):
    root=Path(root); i=root/'input'; a=root/'run'/'artifacts'
    train,val,cal,test=(pd.read_csv(i/f'{s}.csv') for s in ['train','validation','calibration','test'])
    held=pd.read_csv(root/'held_labels.csv')
    report=json.loads((a/'report.json').read_text())
    v=pd.read_csv(a/'validation_predictions.csv'); c=pd.read_csv(a/'calibration_predictions.csv'); p=pd.read_csv(a/'predictions.csv')
    assert [*v.columns]==['row_id','ridge','extra_trees','hist_gradient','mean']
    assert [*c.columns]==['row_id','prediction']
    assert [*p.columns]==['row_id','prediction','lower','upper','baseline_prediction']
    assert set(report)=={'selected','validation_rmse','calibration_n','quantile_k','radius','test_rows'}
    for inp,out in [(val,v),(cal,c),(test,p),(test,held)]:
        assert inp.row_id.is_unique and out.row_id.is_unique
        np.testing.assert_array_equal(inp.row_id,out.row_id)
        assert np.isfinite(out.to_numpy()).all()
    assert 'strength_mpa' not in test
    sets=[set(z.mix_id) for z in [train,val,cal,test]]
    assert all(not x&y for j,x in enumerate(sets) for y in sets[j+1:])
    rmse={k:math.sqrt(sum((val.strength_mpa-v[k])**2)/len(val)) for k in v.columns[1:]}
    assert set(rmse)==set(report['validation_rmse'])
    for k,e in rmse.items(): close(e,report['validation_rmse'][k])
    assert report['selected']==min((k for k in rmse if k!='mean'),key=rmse.get)
    mean=train.strength_mpa.mean()
    close(v['mean'],mean); close(p.baseline_prediction,mean)
    residual=abs(cal.strength_mpa-c.prediction)
    k=math.ceil((len(cal)+1)*.9)
    assert k==report['quantile_k'] and len(cal)==report['calibration_n']
    radius=sorted(residual)[k-1]
    close(radius,report['radius']); close(p.lower,p.prediction-radius); close(p.upper,p.prediction+radius)
    assert len(p)==report['test_rows']
    actual=held.strength_mpa.to_numpy()
    err=np.asarray(p.prediction)-actual
    b_err=np.asarray(p.baseline_prediction)-actual
    in_interval=(actual>=p.lower)&(actual<=p.upper)
    by_mix=pd.DataFrame({'mix':test.mix_id,'covered':in_interval}).groupby('mix').covered.all()
    # Pre-specified empirical group diagnostic; not a formal guarantee on row-level intervals.
    return {'task_contract':'pass','model':'gemini-4-hydrogen','model_ui_generation_seconds':12.7,
      'classical_fits':3,'held_rows':len(p),'held_mixtures':len(by_mix),'selected':report['selected'],'validation_rmse':rmse,
      'calibration_n':len(cal),'quantile_k':k,'radius_mpa':radius,'held_rmse_mpa':float(np.sqrt(np.mean(err**2))),
      'held_mae_mpa':float(np.mean(abs(err))),'baseline_rmse_mpa':float(np.sqrt(np.mean(b_err**2))),
      'baseline_mae_mpa':float(np.mean(abs(b_err))),'row_covered':int(in_interval.sum()),'row_coverage':float(in_interval.mean()),
      'all_rows_covered_mixtures':int(by_mix.sum()),'all_rows_covered_mixture_fraction':float(by_mix.mean()),
      'mean_interval_width_mpa':float((p.upper-p.lower).mean()),'nominal_row_target':.90,
      'scope':'Historical measured material regression; empirical observations only. Mixture dependence invalidates naive row exchangeability guarantee. One code-generation task; manual relay, not official PLE or structural validation.'}
if __name__=='__main__':
    print(json.dumps(validate(sys.argv[1] if len(sys.argv)>1 else '.'),indent=2))
