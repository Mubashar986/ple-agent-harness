"""Opt-in operator binding for a single explicitly designated native source.

The operator, not the model or contents of a source file, supplies this manifest.
The task must independently designate the same path. It does not grant a new
file permission or general-purpose selection among competing sources.
"""
import hashlib
import json
import re

def parse_ods_binding(value):
    if value is None:
        return None
    manifest=json.loads(value)
    if type(manifest) is not dict or set(manifest)!={"role","path","sha256"}:
        raise ValueError("invalid source binding manifest")
    if manifest["role"]!="requested_original":
        raise ValueError("invalid native source role")
    path=manifest["path"]
    if type(path) is not str or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,119}\.ods",path):
        raise ValueError("invalid bound source relative filename")
    if type(manifest["sha256"]) is not str or not re.fullmatch("[0-9a-f]{64}",manifest["sha256"]):
        raise ValueError("invalid bound source digest")
    return path,manifest["sha256"]

def validate_task_binding(binding,instruction):
    if binding is None:return
    path,_=binding
    lines=[line for line in instruction.splitlines() if line.startswith("Requested original:")]
    if lines!=["Requested original: "+path] or "native ods annual join" not in instruction.lower():
        raise ValueError("operator source binding lacks exact task designation")

def verify_bound_bytes(binding,raw):
    if binding is not None and hashlib.sha256(raw).hexdigest()!=binding[1]:
        raise ValueError("bound native source digest mismatch")
