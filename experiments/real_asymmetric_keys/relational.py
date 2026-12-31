"""Observed-only projection and bounded actual SQL execution."""
import csv,hashlib,json,math,re,sqlite3
from pathlib import Path
PROTOCOL=json.loads(Path(__file__).with_name('protocol.json').read_text())
COLUMNS=('country_id','year','region','loss_pct','renewable_pct','status')
def load_sources(root):
    out={}
    for n,want in PROTOCOL['source_sha256'].items():
        b=(root/n).read_bytes()
        if hashlib.sha256(b).hexdigest()!=want:raise ValueError('snapshot hash mismatch '+n)
        meta,rows=json.loads(b)
        if int(meta['pages'])!=1 or len(rows)!=int(meta['total']):raise ValueError('incomplete pagination')
        out[n]=rows
    return out
def create_db(docs):
    db=sqlite3.connect(':memory:')
    meta={r['iso2Code']:(r['id'],r['region']['value']) for r in docs['countries.json']}
    if len(meta)!=len(docs['countries.json']):raise ValueError('duplicate metadata key')
    db.execute('CREATE TABLE countries(country_id TEXT PRIMARY KEY, iso3 TEXT, region TEXT)')
    db.executemany('INSERT INTO countries VALUES(?,?,?)',[(k,*v) for k,v in meta.items() if v[1]!='Aggregates'])
    for name,indicator in [('loss','EG.ELC.LOSS.ZS'),('renewable','EG.ELC.RNEW.ZS')]:
        db.execute(f'CREATE TABLE {name}(country_id TEXT,iso3 TEXT,year INTEGER,value REAL NOT NULL,PRIMARY KEY(country_id,year))')
        rows=docs[name+'.json'];seen=set();records=[]
        for r in rows:
            k=(r['country']['id'],int(r['date']));v=r['value']
            if k in seen or k[0] not in meta or r['indicator']['id']!=indicator:raise ValueError('invalid raw key/indicator')
            seen.add(k)
            if v is None or meta[k[0]][1]=='Aggregates':continue
            if not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=100:raise ValueError('invalid reported percentage')
            records.append((k[0],r['countryiso3code'],k[1],v))
        db.executemany(f'INSERT INTO {name} VALUES(?,?,?,?)',records)
    db.commit()
    return db
def profile(db):
    out={}
    for t in ('loss','renewable'):
        out[t]={'rows':db.execute(f'SELECT count(*) FROM {t}').fetchone()[0],'distinct_country_year':db.execute(f'SELECT count(*) FROM (SELECT country_id,year FROM {t} GROUP BY country_id,year)').fetchone()[0],'distinct_iso3_year':db.execute(f'SELECT count(*) FROM (SELECT iso3,year FROM {t} GROUP BY iso3,year)').fetchone()[0],'blank_iso3':db.execute(f"SELECT count(*) FROM {t} WHERE iso3 IS NULL OR iso3=''").fetchone()[0],'unmatched_metadata':db.execute(f'SELECT count(*) FROM {t} x LEFT JOIN countries c ON x.country_id=c.country_id WHERE c.country_id IS NULL').fetchone()[0]}
    q='SELECT country_id,year FROM loss';r='SELECT country_id,year FROM renewable'
    out['key_domains']={k:db.execute('SELECT count(*) FROM ('+x+')').fetchone()[0] for k,x in [('union',q+' UNION '+r),('intersection',q+' INTERSECT '+r),('loss_only',q+' EXCEPT '+r),('renewable_only',r+' EXCEPT '+q)]}
    return out
def extract_sql(text):
    s=text.strip();m=re.fullmatch(r"```(?:sql|sqlite)?\s*\n(.*?)\n```",s,re.S|re.I)
    if m:s=m.group(1).strip()
    if not re.match(r'(?is)^(SELECT|WITH)\b',s) or len(s)>12000:raise ValueError('expected single SELECT/CTE')
    return s
def query(db,sql):
    # A model query may read only the three in-memory tables, never attach/load/write.
    def auth(action,a,b,c,d):
        if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ and a in {'loss','renewable','countries'}:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (b or '').lower() in {'count','sum','avg','min','max','round','coalesce','ifnull','nullif','abs','cast','trim','lower','upper'}:return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    db.execute('PRAGMA query_only=ON');db.set_authorizer(auth);ticks=0
    def progress():
        nonlocal ticks
        ticks+=1
        return int(ticks>10000)
    db.set_progress_handler(progress,1000)
    try:
        cur=db.execute(sql);names=tuple(x[0] for x in cur.description);rows=cur.fetchmany(1001)
        if len(rows)>1000:raise ValueError('too many output rows')
        return names,rows
    finally:db.set_progress_handler(None,0);db.set_authorizer(None)
def write_csv(path,names,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(names);w.writerows(rows)
