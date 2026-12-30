import argparse,hashlib,json,sqlite3,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description="Run original deterministic fixture checks")
parser.add_argument("--out", help="New directory for test artifacts; default is a fresh temp directory")
a=parser.parse_args()
cases=json.loads((root/"tests/fixtures/cases.json").read_text())
oracle=json.loads((root/"tests/fixtures/expected.json").read_text())
output=Path(a.out).resolve() if a.out else Path(tempfile.mkdtemp(prefix="ple-local-tests-"))
if a.out:
    output.mkdir(parents=True,exist_ok=False)
results={}
for policy in ("latest","strict"):
    observations=[]
    for case in cases:
        case_file=output/(case["id"]+".json")
        case_file.write_text(json.dumps(case))
        directory=output/(policy+"-"+case["id"])
        p=subprocess.run([sys.executable,str(root/"controller.py"),"--case",str(case_file),"--out",str(directory),"--policy",policy],capture_output=True,text=True)
        final=directory/"final.json"
        with sqlite3.connect(directory/"journal.db") as db:
            events=[r[0] for r in db.execute("SELECT stage FROM events ORDER BY seq")]
        if p.returncode==17 and not final.exists():
            result={"status":"interrupted"}
        elif p.returncode==0 and final.exists():
            pointer=json.loads(final.read_text())
            data=(directory/pointer["filename"]).read_bytes()
            assert hashlib.sha256(data).hexdigest()==pointer["sha256"]
            result=json.loads(data)
        elif p.returncode==0:
            result=json.loads(p.stdout)
        else:
            result={"status":"error"}
        wanted=oracle[case["id"]]
        observations.append({"id":case["id"],"result":result,"expected":wanted,"exact":result==wanted,
           "false_confirm":final.exists() and result.get("status") in ("match","mismatch") and result!=wanted,
           "published":final.exists(),"exit":p.returncode,"events":events,"stderr":p.stderr})
    results[policy]={"exact":sum(x["exact"] for x in observations),"denominator":len(observations),
        "false_confirm":sum(x["false_confirm"] for x in observations),"published":sum(x["published"] for x in observations),
        "observations":observations}
(output/"results.json").write_text(json.dumps(results,indent=2)+"\n")
for k,v in results.items():
    print(k,{a:b for a,b in v.items() if a!="observations"})
    print([(x["id"],x["result"]["status"],x["exact"],x["published"]) for x in v["observations"]])

assert results["strict"]["exact"] == 12 and results["strict"]["false_confirm"] == 0
assert results["latest"]["exact"] == 3 and results["latest"]["false_confirm"] == 9
print("Verified all 24 expected fixture outcomes; artifacts:",output)
