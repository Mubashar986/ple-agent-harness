"""Replay captured Gemini 3.8 Flash code on the pinned real NIST/MTC archive."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
from verify import run

HERE = Path(__file__).resolve().parent
SOURCES = {
    "PlateResults_20_samples.QIF": "feec308b1de6c3a4f7ee19a69514dd198f5f2e7fc6302685f82e3359d98c5da3",
    "nist_mtc_crada_plate_Origin_Nikon_Touch_MultiSPC-1.xlsx": "ef876ad0ce16fb8c9f7495149e9d3d5a492727c776763a723e6d0e58209dcdc4",
}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("sources", type=Path)
    p.add_argument("out", type=Path)
    a=p.parse_args()
    src=a.sources.resolve()
    dst=a.out.resolve()
    if a.out.exists() or a.out.is_symlink() or dst.exists() or dst == src or src in dst.parents:
        raise SystemExit("destination must be a new directory outside sources")
    actual={n:digest(src/n) for n in SOURCES}
    if actual != SOURCES:
        raise SystemExit("source hash mismatch")
    subprocess.run([sys.executable, "-I", str(HERE/"flash_generated.py"), str(src/next(iter(SOURCES))), str(dst)],
                   env={"PATH":os.environ["PATH"],"LANG":"C.UTF-8"}, timeout=30, check=True)
    if {n:digest(src/n) for n in SOURCES} != actual:
        raise SystemExit("source changed")
    if sorted(x.name for x in dst.iterdir()) != ["measurements.csv","summary.json"]:
        raise SystemExit("unexpected outputs")
    print(json.dumps(run(src/next(iter(SOURCES)),src/list(SOURCES)[1],dst),indent=2,sort_keys=True))
if __name__=="__main__":
    main()
