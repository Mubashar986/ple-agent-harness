"""Replay real EXP043 Gemini UI responses against pinned public sources.
No LLM, no fabricated data, no official evaluator. Baseline is manually captured CSV.
The original native parser rejection and bounded correction are both retained.
"""
import argparse,hashlib,json,subprocess,sys,zipfile
from pathlib import Path
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def archive(root):
    with zipfile.ZipFile(root/"timeliness-results.zip","w") as z:
        i=zipfile.ZipInfo("timeliness.csv");i.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(i,(root/"timeliness.csv").read_bytes())
def main():
    cli=argparse.ArgumentParser()
    for name in ("docx","pdf","direct","initial","repair","out"):
        cli.add_argument("--"+name,type=Path,required=True)
    a=cli.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    here=Path(__file__).resolve().parent
    sys.path.insert(0,str(here.parents[1]))
    from docx_projection import project_docx
    evidence=json.loads((here/"gemini_ui_rerun.json").read_text())
    for name in ("docx","pdf","direct","initial","repair"):
        assert digest(getattr(a,name))==evidence["input_sha256"][name],name
    arms={n:a.out/n for n in ("direct","initial","repaired")}
    for p in arms.values():p.mkdir()
    (arms["direct"]/"timeliness.csv").write_bytes(a.direct.read_bytes());archive(arms["direct"])
    def plan(p):
        x=json.loads(p.read_text());assert set(x)=={"path","source_path","caption_prefix","columns"};assert x["path"]=="timeliness.csv" and x["source_path"]=="planning.docx"
        return x
    old=plan(a.initial);new=plan(a.repair)
    assert all(old[k]==new[k] for k in ("path","source_path","columns"))
    try:project_docx(a.docx.read_bytes(),old["caption_prefix"],old["columns"])
    except ValueError as e:
        err=type(e).__name__+": "+str(e)
        assert err==evidence["initial_error"];(arms["initial"]/"actual-error.txt").write_text(err+"\n")
    else:raise AssertionError("expected original actual rejection")
    data,audit=project_docx(a.docx.read_bytes(),new["caption_prefix"],new["columns"])
    (arms["repaired"]/"timeliness.csv").write_bytes(data);archive(arms["repaired"])
    (arms["repaired"]/"projection-audit.json").write_text(json.dumps(audit,indent=2)+"\n")
    for name in ("direct","repaired"):
        root=arms[name]
        verify=subprocess.check_output([sys.executable,str(here/"verify.py"),str(a.docx),str(a.pdf),str(root)],text=True)
        r=json.loads(verify);assert r==evidence["verification"][name]
        (root/"verification.json").write_text(verify)
        for f,h in evidence["output_sha256"].items():assert digest(root/f)==h
    assert (arms["direct"]/"timeliness.csv").read_bytes()==(arms["repaired"]/"timeliness.csv").read_bytes()
    print(json.dumps({"verified":True,"direct":65,"typed_initial":"rejected before writing","typed_repair":65,"same_artifacts":True,"native_api":False},indent=2))
if __name__=="__main__":main()
