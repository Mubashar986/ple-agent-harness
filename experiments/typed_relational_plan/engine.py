"""Bounded observed-data SQL engine and typed-plan compiler; no arbitrary code generation."""
import csv,hashlib,json,math,re,sqlite3
from pathlib import Path
CFG=json.loads(Path(__file__).with_name('protocol.json').read_text())
COLUMNS=('country_id','year','region','left_value','right_value','status')
def load_sources(root,dataset):
    spec=CFG['data'][dataset];docs={}
    for name,sha in spec['sha256'].items():
        raw=(root/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('snapshot digest mismatch')
        meta,rows=json.loads(raw)
        if int(meta['pages'])!=1 or int(meta['total'])!=len(rows):raise ValueError('incomplete source')
        docs[name]=rows
    return docs
def create_db(docs,dataset):
    db=sqlite3.connect(':memory:');spec=CFG['data'][dataset]
    meta={x['iso2Code']:x['region']['value'] for x in docs['countries.json']}
    if len(meta)!=len(docs['countries.json']):raise ValueError('duplicate metadata')
    db.execute('CREATE TABLE countries(country_id TEXT PRIMARY KEY,region TEXT)')
    db.executemany('INSERT INTO countries VALUES(?,?)',[(k,v) for k,v in meta.items() if v!='Aggregates'])
    for side in ('left','right'):
        name=side+'_measurements';db.execute(f'CREATE TABLE {name}(country_id TEXT,year INTEGER,value REAL NOT NULL,PRIMARY KEY(country_id,year))')
        seen=set();rows=[]
        for x in docs[side+'.json']:
            k=(x['country']['id'],int(x['date']));v=x['value']
            if k in seen or k[0] not in meta or x['indicator']['id']!=spec[side+'_indicator']:raise ValueError('invalid source key/indicator')
            seen.add(k)
            if v is None or meta[k[0]]=='Aggregates':continue
            if not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or ('%' in spec[side+'_unit'] and v>100):raise ValueError('invalid source value')
            rows.append((*k,v))
        db.executemany(f'INSERT INTO {name} VALUES(?,?,?)',rows)
    db.commit();return db
def profile(db):
    a='SELECT country_id,year FROM left_measurements';b='SELECT country_id,year FROM right_measurements'
    out={k:db.execute('SELECT count(*) FROM ('+s+')').fetchone()[0] for k,s in [('left',a),('right',b),('union',a+' UNION '+b),('intersection',a+' INTERSECT '+b),('left_only',a+' EXCEPT '+b),('right_only',b+' EXCEPT '+a)]}
    # This is actual logical work using source data, no target values disclosed.
    out['unique_country_year']=all(out[k]==db.execute('SELECT count(*) FROM (SELECT DISTINCT country_id,year FROM '+k+'_measurements)').fetchone()[0] for k in ('left','right'))
    return out
def unwrap(text,lang):
    s=text.strip();m=re.fullmatch(r'```(?:'+lang+r')?\s*\n(.*?)\n```',s,re.S|re.I)
    return m.group(1).strip() if m else s
def extract_sql(text):
    s=unwrap(text,'sql|sqlite')
    if not re.match(r'(?is)^(SELECT|WITH)\b',s) or len(s)>12000:raise ValueError('expected single read-only SELECT')
    return s
def parse_plan(text):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate plan field')
            d[k]=v
        return d
    s=unwrap(text,'json');p=json.loads(s,object_pairs_hook=unique)
    if type(p) is not dict or set(p)!={'join','keys','metadata_join'}:raise ValueError('exact plan fields required')
    if p['join'] not in ('inner','left','right','full') or p['keys'] not in (['country_id'],['country_id','year']) or p['metadata_join'] not in ('inner','left'):raise ValueError('plan outside typed grammar')
    return p
def compile_plan(p):
    """Host compiles only enumerated operations. No silent repair/choice substitution."""
    # Validate programmatic callers too.
    p=parse_plan(json.dumps(p))
    join={'inner':'INNER JOIN','left':'LEFT JOIN','right':'RIGHT JOIN','full':'FULL OUTER JOIN'}[p['join']]
    meta={'inner':'INNER JOIN','left':'LEFT JOIN'}[p['metadata_join']]
    condition=' AND '.join('l.'+k+' = r.'+k for k in p['keys'])
    return f"""WITH combined AS (
SELECT COALESCE(l.country_id,r.country_id) AS country_id,
COALESCE(l.year,r.year) AS year, l.value AS left_value, r.value AS right_value,
CASE WHEN l.country_id IS NOT NULL AND r.country_id IS NOT NULL THEN 'both'
WHEN l.country_id IS NOT NULL THEN 'left_only' ELSE 'right_only' END AS status
FROM left_measurements l {join} right_measurements r ON {condition}
)
SELECT b.country_id,b.year,c.region,b.left_value,b.right_value,b.status
FROM combined b {meta} countries c ON b.country_id=c.country_id
ORDER BY b.country_id,b.year;"""
def query(db,sql):
    def auth(action,a,b,c,d):
        if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ and a in {'left_measurements','right_measurements','countries'}:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (b or '').lower() in {'count','sum','avg','min','max','round','coalesce','ifnull','nullif','abs','cast','trim','lower','upper'}:return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    db.execute('PRAGMA query_only=ON');db.set_authorizer(auth);ticks=0
    def budget():
        nonlocal ticks
        ticks+=1;return int(ticks>10000)
    db.set_progress_handler(budget,1000)
    try:
        c=db.execute(sql);names=tuple(x[0] for x in c.description);rows=c.fetchmany(1501)
        if len(rows)>1500:raise ValueError('output exceeds 1500 row limit')
        return names,rows
    finally:db.set_progress_handler(None,0);db.set_authorizer(None)
def write_csv(path,names,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(names);w.writerows(rows)
