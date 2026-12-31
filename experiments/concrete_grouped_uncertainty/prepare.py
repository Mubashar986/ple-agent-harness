"""Real UCI Yeh concrete measurements; group by seven mixture ingredients."""
import hashlib,json,io,zipfile,sys
from pathlib import Path
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
cols=['cement','slag','ash','water','superplasticizer','coarse','fine','age_days','strength_mpa']
def prepare(source, dest):
    d=Path(dest); d.mkdir(parents=True,exist_ok=True)
    raw=Path(source).read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z: df=pd.read_excel(io.BytesIO(z.read('Concrete_Data.xls')))
    assert df.shape==(1030,9)
    df.columns=cols
    assert df.notna().all().all()
    df.insert(0,'row_id',range(len(df)))
    ingredients=cols[:7]
    g=df.groupby(ingredients,sort=True).ngroup()
    df['mix_id']=g
    first=GroupShuffleSplit(n_splits=1,test_size=.20,random_state=1701)
    rest,test=next(first.split(df,groups=g))
    second=GroupShuffleSplit(n_splits=1,test_size=.25,random_state=1702)
    rest2,cal=next(second.split(df.iloc[rest],groups=g.iloc[rest]))
    remain,cal=rest[rest2],rest[cal]
    third=GroupShuffleSplit(n_splits=1,test_size=1/3,random_state=1703)
    tr,va=next(third.split(df.iloc[remain],groups=g.iloc[remain]))
    splits={'train':remain[tr],'validation':remain[va],'calibration':cal,'test':test}
    group_sets=[set(g.iloc[ix]) for ix in splits.values()]
    assert all(not a&b for i,a in enumerate(group_sets) for b in group_sets[i+1:])
    assert sum(map(len,splits.values()))==len(df)
    counts={}
    for name,idx in splits.items():
        part=df.iloc[idx].sort_values('row_id')
        counts[name]={'rows':len(part),'mixtures':int(part.mix_id.nunique())}
        if name=='test':
            part[['row_id','strength_mpa']].to_csv(d.parent/'held_labels.csv',index=False)
            part=part.drop(columns='strength_mpa')
        part.to_csv(d/f'{name}.csv',index=False)
    record={'source':'https://archive.ics.uci.edu/static/public/165/concrete+compressive+strength.zip','doi':'10.24432/C5PK67','license':'CC BY 4.0','author':'I-Cheng Yeh','sha256':hashlib.sha256(raw).hexdigest(),'rows':len(df),'unique_mixtures':int(g.nunique()),'splits':counts,'seeds':[1701,1702,1703],'group_key':ingredients}
    (d.parent/'source_record.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2))
if __name__=='__main__': prepare(*sys.argv[1:])
