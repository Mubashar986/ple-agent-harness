"""Independent checker: use source rows and standard statistics, never renderer intermediate JSON."""
from pathlib import Path
from openpyxl import load_workbook
import json,math,re,statistics,sys,hashlib
source=Path(sys.argv[1]); output=Path(sys.argv[2]); result_file=Path(sys.argv[3])
v=load_workbook(output,data_only=True); f=load_workbook(output,data_only=False)
checks=[]; summaries=[]; failures=[]
def ck(group,key,got,want):
    if type(want) in (int,float): ok=type(got) in (int,float) and math.isclose(got,want,rel_tol=1e-10,abs_tol=1e-9)
    else: ok=got==want
    checks.append((group,ok))
    if not ok: failures.append({'group':group,'key':key,'actual':got,'expected':want})
ck('structure','sheetnames',v.sheetnames,['Summary','Source20','Source30'])
ck('structure','opening',v.active.title,'Summary')
props=[('E-modulus','GPa',8),('Max stress','MPa',10),('Uniform strain','%',11)]
for index,gauge in enumerate((20,30)):
    filename=f'Carbon {gauge} mm Results.xlsx'
    raw=load_workbook(source/filename,read_only=True,data_only=True)
    full=list(raw['Sheet1'].values)
    original=[(i,r) for i,r in enumerate(full,1) if type(r[0]) is str and re.fullmatch(r'T\d+_S\d+',r[0])]
    s=v[f'Source{gauge}']; sm=v['Summary']; sf=f['Summary']
    ck('provenance','file',s['B5'].value,filename)
    ck('provenance','DOI',s['B7'].value,'https://doi.org/10.5281/zenodo.4033353')
    ck('provenance','source sheet',s['C8'].value,'Sheet1')
    ck('provenance','excluded source',s['E8'].value,len(full)-len(original))
    ck('provenance','original total',s['F8'].value,'Original rows: '+str(len(full)))
    ck('structure','last data row',s.max_row,len(original)+10)
    ck('structure','header',[s.cell(10,i).value for i in range(2,7)],['Source row','Specimen','E-modulus [GPa]','Max stress [MPa]','Uniform strain [%]'])
    for k,(row,values) in enumerate(original,11):
        expected=[row,values[0],values[8],values[10],values[11]]
        for c,want in enumerate(expected,2): ck('source_cells',f'{gauge}:{k}:{c}',s.cell(k,c).value,want)
    for j,want in enumerate([gauge,len(original),len(full)-len(original)],2):
        ck('counts',f'{gauge}:{j}',sm.cell(9+index,j).value,want)
    end=10+len(original)
    ck('formula_refs','accepted',sf[f'C{9+index}'].value,f"=COUNTA('Source{gauge}'!C11:C{end})")
    ck('formula_refs','excluded',sf[f'D{9+index}'].value,f"='Source{gauge}'!E8")
    for i,(name,unit,col) in enumerate(props):
        row=13+index*3+i
        x=[rec[col] for _,rec in original if type(rec[col]) in (int,float)]
        mean=statistics.mean(x); sd=statistics.stdev(x)
        stats=[len(x),mean,sd,statistics.median(x),min(x),max(x),sd/mean*100]
        for c,want in enumerate([gauge,name,unit],2):ck('summary_labels',f'{row}:{c}',sm.cell(row,c).value,want)
        for c,want in enumerate(stats,5):ck('summary_values',f'{row}:{c}',sm.cell(row,c).value,want)
        C='DEF'[i]; r=f"'Source{gauge}'!{C}11:{C}{end}"
        for c,fn in enumerate(['COUNT','AVERAGE','STDEV.S','MEDIAN','MIN','MAX'],5):
            got=sf.cell(row,c).value
            want=f'={fn}({r})'
            if fn=='STDEV.S' and got==f'=_xlfn.STDEV.S({r})': got=want
            ck('formula_refs',f'{row}:{c}',got,want)
        ck('formula_refs',f'{row}:CV',sf.cell(row,11).value,f'=IF(F{row}=0,"n.a.",G{row}/F{row}*100)')
        summaries.append({'gauge_mm':gauge,'property':name,'unit':unit,'n':len(x),'mean':mean,'sample_sd':sd,'median':statistics.median(x),'min':min(x),'max':max(x),'cv_pct':sd/mean*100})
    raw.close()
errors=[(s.title,c.coordinate,c.value) for s in v for row in s for c in row if c.data_type=='e']
ck('structure','cached errors',errors,[])
ck('structure','external links',len(f._external_links),0)
groups={g:{'correct':sum(ok for name,ok in checks if name==g),'total':sum(name==g for name,ok in checks)} for g in sorted({g for g,_ in checks})}
result={'groups':groups,'correct':sum(ok for _,ok in checks),'total':len(checks),'failures':failures,'summaries':summaries,'workbook_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}
result_file.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='summaries'},indent=2))
raise SystemExit(bool(failures))
