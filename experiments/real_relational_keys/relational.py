"""Real-source parsing, measured key profiling and bounded query execution."""
import hashlib,json,sqlite3,math,re,csv,io
from pathlib import Path
PROTOCOL=json.loads(Path(__file__).with_name("protocol.json").read_text())
COLUMNS=("country_id","year","region","population","access_pct","status","estimated_without_access")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def load_sources(root):
    doc={}
    for name,wanted in PROTOCOL["source_sha256"].items():
        raw=(root/name).read_bytes()
        if digest(raw)!=wanted:raise ValueError("source snapshot changed: "+name)
        meta,rows=json.loads(raw)
        if int(meta["pages"])!=1 or len(rows)!=int(meta["total"]):raise ValueError("incomplete source")
        doc[name]=rows
    return doc
def create_db(doc):
    db=sqlite3.connect(":memory:")
    for key,indicator in [("access","EG.ELC.ACCS.ZS"),("population","SP.POP.TOTL")]:
        db.execute(f"CREATE TABLE {key}(country_id TEXT, iso3 TEXT, year INTEGER, value REAL, PRIMARY KEY(country_id,year))")
        records=[]
        for r in doc[key+".json"]:
            if r["indicator"]["id"]!=indicator:raise ValueError("unexpected indicator")
            v=r["value"]
            if v is not None and (not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or (key=="access" and v>100)):raise ValueError("invalid value")
            records.append((r["country"]["id"],r["countryiso3code"],int(r["date"]),v))
        db.executemany(f"INSERT INTO {key} VALUES(?,?,?,?)",records)
    db.execute("CREATE TABLE countries(country_id TEXT PRIMARY KEY, iso3 TEXT, region TEXT)")
    db.executemany("INSERT INTO countries VALUES(?,?,?)",[(r["iso2Code"],r["id"],r["region"]["value"]) for r in doc["countries.json"]])
    db.commit()
    return db
def profile(db):
    out={}
    for t in ["access","population"]:
        total=db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        d={}
        for key in ["country_id","iso3"]:
            distinct=db.execute(f"SELECT count(*) FROM (SELECT {key},year FROM {t} GROUP BY {key},year)").fetchone()[0]
            blank=db.execute(f"SELECT count(*) FROM {t} WHERE {key} IS NULL OR {key}=''").fetchone()[0]
            d[key]={"distinct_key_year":distinct,"blank_keys":blank}
        out[t]={"rows":total,"candidate_keys":d,"unmatched_country_id_metadata":db.execute(f"SELECT count(*) FROM {t} x LEFT JOIN countries c ON x.country_id=c.country_id WHERE c.country_id IS NULL").fetchone()[0]}
    out["countries"]={"rows":db.execute("SELECT count(*) FROM countries").fetchone()[0],"distinct_country_id":db.execute("SELECT count(DISTINCT country_id) FROM countries").fetchone()[0]}
    out["matching_country_id_year"]=db.execute("SELECT count(*) FROM population p JOIN access a ON p.country_id=a.country_id AND p.year=a.year").fetchone()[0]
    return out
def extract_sql(text):
    s=text.strip()
    m=re.fullmatch(r"```(?:sql|sqlite)?\s*\n(.*?)\n```",s,re.S|re.I)
    if m:s=m.group(1).strip()
    if not re.match(r"(?is)^(SELECT|WITH)\b",s) or len(s)>12000:raise ValueError("expected a single SELECT query")
    return s
def query(db,sql):
    allowed_tables={"access","population","countries"}
    def auth(action,a,b,c,d):
        if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ and a in allowed_tables:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (b or "").lower() in {"count","sum","avg","min","max","round","coalesce","ifnull","nullif","abs","cast","trim","lower","upper"}:return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    db.execute("PRAGMA query_only=ON")
    db.set_authorizer(auth)
    ticks=0
    def budget():
        nonlocal ticks
        ticks+=1
        return int(ticks>10000)
    db.set_progress_handler(budget,1000)
    try:
        cur=db.execute(sql)
        names=tuple(x[0] for x in cur.description)
        rows=cur.fetchmany(1001)
        if len(rows)>1000:raise ValueError("too many result rows")
        return names,rows
    finally:
        db.set_progress_handler(None,0);db.set_authorizer(None)
def write_csv(path,names,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(names);w.writerows(rows)
