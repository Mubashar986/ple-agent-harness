"""Replay the captured EXP017 Gemini Helium code, using the original real UCI dataset.
This replays code, not Gemini inference. Historical material research only.
"""
import hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
from prepare import prepare
from verify import validate

HERE = Path(__file__).resolve().parent
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def replay(source, dest):
    source, dest = Path(source).resolve(), Path(dest).resolve()
    record = json.loads((HERE / "gemini_ui_rerun.json").read_text())
    if sha(source) != record["source"]["sha256"]:
        raise ValueError("Source identity mismatch")
    if sha(HERE / "helium_ui.py") != record["script_sha256"]:
        raise ValueError("Captured response identity mismatch")
    dest.mkdir(parents=True, exist_ok=False)
    prepare(source, dest / "input")
    run = dest / "run"
    shutil.copytree(dest / "input", run / "input")
    shutil.copy2(HERE / "helium_ui.py", run / "helium_ui.py")
    env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in os.environ}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    subprocess.run([sys.executable, "-I", "helium_ui.py"], cwd=run, env=env, check=True, timeout=120)
    computed = validate(dest)
    actual = {p.name: sha(p) for p in (run / "artifacts").iterdir()}
    if actual != record["output_sha256"]:
        raise ValueError("Artifact hash mismatch; check pinned dependency versions")
    for key in ("selected", "test_rows", "held_rows", "held_mixtures", "row_covered", "all_rows_covered_mixtures"):
        if key in computed and computed[key] != record[key]:
            raise ValueError(f"Verification mismatch: {key}")
    # The original verifier hardcodes historical Hydrogen metadata: do not present it as new inference.
    computed.pop("model_ui_generation_seconds")
    computed["model"] = "captured Gemini Helium code replay, no new LLM call"
    print(json.dumps(computed, indent=2))
    return computed

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python replay_helium.py SOURCE_ZIP NEW_OUTPUT_DIR")
    replay(sys.argv[1], sys.argv[2])
