"""Validate data-independent Gemini plan against actual source schema and extract records."""
import hashlib,json,math,re,sys
from pathlib import Path
from openpyxl import load_workbook
ROOT=Path(sys.argv[1])
PLAN=Path(sys.argv[2])
OUT=Path(sys.argv[3])
def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError('duplicate key: '+k)
        obj[k]=v
    return obj
p=json.loads(PLAN.read_text(),object_pairs_hook=unique)
assert set(p)=={'sources','id_column','properties','operations','scope_note'}
assert p['id_column']=='A'
assert p['operations']==['count','mean','sample_sd','median','min','max','cv_pct']
assert len(p['properties'])==3
assert [(x['name'],x['unit']) for x in p['properties']]==[('E-modulus','GPa'),('Max stress','MPa'),('Uniform strain','%')]
assert isinstance(p['scope_note'],str) and len(p['scope_note'])<500
assert len(p['sources'])==2
hashes={20:'cbff65ba9240ba85ccf05c24d0a5fc8f86930dc5a7a3d4f409fc6fa7354d574f',30:'b47bc588f0791a865edad075d255b96e3499d0bec343481c54a3c25c4379efab'}
assert sorted(x['gauge_mm'] for x in p['sources'])==[20,30]
sources=[]
for s in p['sources']:
    assert set(s)=={'file','source_sheet','output_sheet','gauge_mm','first_data_row','last_data_row','excluded_rows'}
    g=s['gauge_mm']; name=f'Carbon {g} mm Results.xlsx'
    assert s['file']==name and s['source_sheet']=='Sheet1' and s['output_sheet']==f'Source{g}'
    file=ROOT/name
    assert hashlib.sha256(file.read_bytes()).hexdigest()==hashes[g]
    w=load_workbook(file,data_only=True,read_only=True); ws=w[s['source_sheet']]
    all_rows=list(ws.iter_rows(values_only=True))
    ids=[i for i,r in enumerate(all_rows,1) if isinstance(r[0],str) and re.fullmatch(r'T\d+_S\d+',r[0])]
    assert ids==list(range(s['first_data_row'],s['last_data_row']+1))
    assert s['excluded_rows']==ws.max_row-len(ids)
    assert all_rows[4][0]=='Specimen'
    for prop in p['properties']:
        assert set(prop)=={'name','column','unit'}
        assert re.fullmatch('[A-M]',prop['column'])
        header=' '.join(all_rows[4][ord(prop['column'])-ord('A')].split())
        assert header==f"{prop['name']} [{prop['unit']}]"
    records=[]
    for i in ids:
        v=[all_rows[i-1][ord(prop['column'])-ord('A')] for prop in p['properties']]
        assert all(x is None or (type(x) in (float,int) and math.isfinite(x)) for x in v)
        records.append([i,all_rows[i-1][0],*v])
    assert len({r[1] for r in records})==len(records)
    sources.append({**s,'sha256':hashes[g],'total_physical_rows':ws.max_row,'records':records})
    w.close()
result={'source_url':'https://doi.org/10.5281/zenodo.4033353','citation':'Kumar, Mikkelsen, Lilholt & Madsen (2020), Single fiber tensile test - Glass and Carbon fibers. CC BY 4.0.','properties':p['properties'],'operations':p['operations'],'scope_note':p['scope_note'],'sources':sources}
OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print('PASS actual source schema, exact map, IDs and row boundaries:',[(s['gauge_mm'],len(s['records']),s['excluded_rows']) for s in sources])
