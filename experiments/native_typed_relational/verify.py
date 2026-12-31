"""Independent expected union from original WDI JSON, audit, archive, provenance."""
import hashlib,json,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"typed_relational_plan"))
from verify import verify
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source,dataset,root=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])
result=verify(source,dataset,root/"measurements.csv");assert result["complete"],result
a=json.loads((root/"audit.json").read_text())
assert a["plan"]["join"]=="full" or (not result["expected_status_counts"].get("left_only") and a["plan"]["join"]=="right") or (not result["expected_status_counts"].get("right_only") and a["plan"]["join"]=="left")
assert a["plan"]["keys"]==["country_id","year"] and a["plan"]["metadata_join"] in ("left","inner")
assert a["output_rows"]==result["expected_keys"]==a["actual_union"]
assert a["status_counts"]==result["expected_status_counts"]
assert a["actual_intersection"]==result["expected_status_counts"].get("both",0)
assert a["source_rows"]["left"]==result["expected_status_counts"].get("both",0)+result["expected_status_counts"].get("left_only",0)
assert a["source_rows"]["right"]==result["expected_status_counts"].get("both",0)+result["expected_status_counts"].get("right_only",0)
assert a["source_url"]=="https://api.worldbank.org/v2/"
assert a["source_sha256"]=={n:digest(root/f"{n}.csv") for n in ("left","right","metadata")}
assert a["csv_sha256"]==digest(root/"measurements.csv")
with zipfile.ZipFile(root/"results.zip") as z:
    assert z.namelist()==["audit.json","measurements.csv"] and z.testzip() is None
    for n in z.namelist():assert z.read(n)==(root/n).read_bytes()
result.update({"audit_verified":True,"archive_verified":True,"plan":a["plan"]})
print(json.dumps(result,sort_keys=True))
