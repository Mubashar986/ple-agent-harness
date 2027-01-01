"""Inspect genuine, retained Gemini response records without emitting raw data.

Usage: python audit_actual.py /path/api-attempt-telemetry.csv /path/retained-runs
The CSV and raw provider responses are private inputs, not repository fixtures.
No provider requests, no invented/injected results, no tool execution.
"""
import collections
import csv
import hashlib
import json
import pathlib
import sys
from provider_outcome import gate_response, gate_transport

def audit(ledger_path, run_root):
    entries = list(csv.DictReader(ledger_path.open(newline="")))
    buckets = collections.Counter()
    gate = collections.Counter()
    full_preserved = signed_preserved = calls_preserved = 0
    for row in entries:
        observed = row["observed_response"] == "True"
        status = int(row["http_status"]) if row["http_status"] else None
        error = "URLError" if row["outcome"] == "transport URLError" else None
        transport = gate_transport(status, error, observed)
        buckets[transport] += 1
        if not observed:
            continue
        path = run_root / row["run"] / f'response-{int(row["request_number"]):02d}.json'
        raw = json.loads(path.read_bytes())
        choice = raw["choices"][0]
        assert choice.get("finish_reason") == row["finish_reason"]
        before = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).digest()
        result = gate_response(raw)
        gate[result.code] += 1
        assert hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).digest() == before
        if result.accepted:
            assert result.message is choice["message"]
            full_preserved += 1
            for tool in result.message.get("tool_calls") or []:
                calls_preserved += 1
                if "extra_content" in tool:
                    signed_preserved += 1
        else:
            assert result.message is None
    # Expected counts are derived from actual recorded ledger, not a simulated provider.
    assert len(entries) == 15
    assert sum(gate.values()) == 7
    assert buckets == {"response_observed":7,"http_503":4,
                       "response_unobserved":3,"transport_error":1}
    assert gate == {"complete_tool_turn":6,"incomplete_length":1}
    assert full_preserved == 6 and signed_preserved == 6
    return {"source":"retained Jan 1 actual Gemini API records",
            "requests_recorded":len(entries),"transport":dict(sorted(buckets.items())),
            "observed_response_gate":dict(sorted(gate.items())),
            "unchanged_message_objects":full_preserved,"tool_calls_preserved":calls_preserved,
            "tool_calls_with_extra_content_preserved":signed_preserved,
            "no_model_requests_by_audit":True,"no_tool_dispatch_by_audit":True,
            "official_ple":False,"new_model_experiments":0,
            "limitations":"Pure gate on recorded actual metadata; no integrated controller error-path execution or live provider run."}

if __name__ == "__main__":
    print(json.dumps(audit(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2])),indent=2))
