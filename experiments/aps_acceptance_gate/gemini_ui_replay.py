"""Replay the captured Gemini UI selections on the pinned historical UCI data.
No new LLM call, no synthetic data, no operational recommendation.
Run from a fresh copy: python gemini_ui_replay.py --source ZIP --out NEW_DIRECTORY
"""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
import experiment as e
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True);parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    evidence=json.loads(Path(__file__).with_name("gemini_ui_rerun.json").read_text())
    os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
    v=e.train(args.source,args.out)
    for name,raw in evidence["responses"].items():
        path=args.out/(name+"-response.json");path.write_text(raw)
        assert json.loads(raw)==v["expected_selection"]
    files=["helium-response.json","hydrogen-response.json","validation.json","trained.joblib"]
    (args.out/"pre-test-lock.sha256").write_text("".join(f"{sha(args.out/name)}  {name}\n" for name in files))
    r=e.test(args.source,args.out,json.loads((args.out/"helium-response.json").read_text()))
    assert r["test"]==evidence["test"]
    for name,want in evidence["artifact_sha256"].items():
        assert sha(args.out/name)==want,(name,sha(args.out/name),want)
    print(json.dumps({"verified":True,"test_rows":16000,"source_sha256":sha(args.source),"method":"replay of captured UI choices; no new inference"},indent=2))
if __name__=="__main__":main()
