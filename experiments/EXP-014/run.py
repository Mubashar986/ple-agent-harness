import csv, sqlite3, zipfile, io, sys, pathlib, hashlib, json, collections, math
from decimal import Decimal
from datetime import datetime
BASE=pathlib.Path(__file__).parent
expected_headers='month intervals days total_kwh peak_kw p95_kw maximum_load_kwh largest_day largest_day_kwh'.split()
def source(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest()=='d82d28b33780ff1582507fcf08ae764ff648af459d58234370c551e62aadeaef'
    with zipfile.ZipFile(p) as z, z.open('Steel_industry_data.csv') as f:
        rows=[]
        for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
            d,t=r['date'].split()
            day=datetime.strptime(d,'%d/%m/%Y').date().isoformat()
            e=Decimal(r['Usage_kWh'])*100
            assert e==int(e) and e>=0
            rows.append((day,t,int(e),r['Load_Type']))
    assert len(rows)==35040 and len({(r[0],r[1]) for r in rows})==35040
    assert all(n==96 for n in collections.Counter(r[0] for r in rows).values())
    return rows
def oracle(rows):
    groups=collections.defaultdict(list)
    for row in rows: groups[row[0][:7]].append(row)
    out=[]
    for month, rr in sorted(groups.items()):
        daytot=collections.Counter()
        for d,t,e,l in rr: daytot[d]+=e
        best=min(daytot,key=lambda d:(-daytot[d],d))
        values=sorted(r[2] for r in rr); n=len(values)
        out.append([month,n,len(daytot),sum(values)/100,max(values)/25,values[(95*n+99)//100-1]/25,sum(r[2] for r in rr if r[3]=='Maximum_Load')/100,best,daytot[best]/100])
    return out
def execute(rows, sql):
    db=sqlite3.connect(':memory:')
    db.execute('create table readings(day text,time text,usage_centi_kwh integer,load_type text)')
    db.executemany('insert into readings values (?,?,?,?)',rows)
    db.commit()
    db.execute('pragma query_only=ON')
    allowed={sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_FUNCTION,sqlite3.SQLITE_RECURSIVE}
    db.set_authorizer(lambda action,arg1,arg2,dbname,src: sqlite3.SQLITE_OK if action in allowed and (action!=sqlite3.SQLITE_READ or arg1=='readings') and (action!=sqlite3.SQLITE_FUNCTION or arg2 in {'substr','count','sum','max','min','row_number','ceil','round','cast','coalesce','ifnull','rank','dense_rank'}) else sqlite3.SQLITE_DENY)
    ticks=[0]
    def progress():
        ticks[0]+=1
        return int(ticks[0]>50000)
    db.set_progress_handler(progress,1000)
    try:
        cur=db.execute(sql)
        result=cur.fetchmany(100)
        return [x[0] for x in cur.description],result
    finally: db.close()
def main():
    p=pathlib.Path(sys.argv[1]); rows=source(p); expected=oracle(rows)
    for file in map(pathlib.Path,sys.argv[2:]):
        target=BASE/'outputs'/file.stem; target.mkdir(parents=True,exist_ok=True)
        report={'source_rows':len(rows),'query_sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'expected_rows':12,'expected_fields':108}
        try:
            cols,got=execute(rows,file.read_text().strip())
            report.update(headers=cols,header_match=cols==expected_headers,actual_rows=len(got))
            with (target/'report.csv').open('w') as f:
                w=csv.writer(f); w.writerow(cols); w.writerows(got)
            def eq(a,b):
                return isinstance(a,(int,float)) and math.isclose(a,b,rel_tol=0,abs_tol=1e-7) if isinstance(b,(int,float)) else a==b
            mismatches=[]
            for i,row in enumerate(expected):
                for j,v in enumerate(row):
                    a=got[i][j] if i<len(got) and j<len(got[i]) else None
                    if not eq(a,v): mismatches.append([i+1,expected_headers[j],a,v])
            report.update(correct_fields=108-len(mismatches),mismatches=mismatches,pass_all=cols==expected_headers and len(got)==12 and not mismatches)
        except Exception as e: report.update(correct_fields=0,pass_all=False,error=str(e))
        (target/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
        print(file.stem,json.dumps(report))
if __name__=='__main__':main()
