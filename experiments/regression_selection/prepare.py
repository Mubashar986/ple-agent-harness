import io,zipfile,hashlib,json
from pathlib import Path
import pandas as pd,numpy as np
P=Path(__file__).resolve().parent
archive=P.parent.parent/'real-data/uci-ccpp/dataset.zip'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='cc7b2a4977c0a44e8221c91d9a7e5746b3c68186cff7e5c61c70af6432b98c7a'
with zipfile.ZipFile(archive) as z:x=pd.read_excel(io.BytesIO(z.read('CCPP/Folds5x2_pp.xlsx')),sheet_name=0)
assert list(x)==['AT','V','AP','RH','PE'] and x.shape==(9568,5) and np.isfinite(x.to_numpy()).all()
def assign(row):
 s='|'.join(format(v,'.2f') for v in row)
 d=int(hashlib.sha256(s.encode()).hexdigest(),16)%10
 return 'train' if d<6 else 'validation' if d<8 else 'test'
x['split']=x[['AT','V','AP','RH']].apply(assign,axis=1)
x.insert(0,'row_id',np.arange(1,len(x)+1))
assert x.groupby(['AT','V','AP','RH'])['split'].nunique().max()==1
(P/'sources').mkdir(exist_ok=True)
x.to_csv(P/'sources/data.csv',index=False,float_format='%.2f')
manifest={'rows':len(x),'columns':['AT','V','AP','RH','PE'],'split_counts':x.split.value_counts().to_dict(),'distinct_predictor_tuples':len(x.drop_duplicates(['AT','V','AP','RH'])),'data_sha256':hashlib.sha256((P/'sources/data.csv').read_bytes()).hexdigest()}
(P/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
