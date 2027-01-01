#!/usr/bin/env python3
"""Which continuum choice reverses the 4.3 µm contrast?

Group the 30 predeclared windows by continuum definition; calculate the count of positive and negative signed significances and the envelope of descriptive z.
Boundary: Window combinations overlap and are not independent; this does not establish or exclude any molecule.

Run from any directory: python research/rd_20270101.py
Prints JSON; requires only the Python standard library.
"""
import csv
import hashlib
import io
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "results/band_contrast_multiverse.csv"
EXPECTED_GIT_BLOB = "018d87811cfd1c1bb5ce7853b702c42ed9eaae79"
payload = (ROOT / SOURCE).read_bytes()
blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
if blob != EXPECTED_GIT_BLOB:
    raise SystemExit(f"Input revision mismatch: {blob} != {EXPECTED_GIT_BLOB}")
raw = payload.decode("utf-8-sig")

def read_csv():
    return list(csv.DictReader(io.StringIO(raw)))

def read_json():
    return json.loads(raw)

rows=read_csv()
out=[]
for k in sorted({r["continuum_id"] for r in rows}):
    v=[float(r["signed_sigma"]) for r in rows if r["continuum_id"]==k]
    out.append([k,len(v),sum(x>0 for x in v),sum(x<0 for x in v),round(min(v),3),round(max(v),3)])
headline=f"{sum(r[2] for r in out)} positive and {sum(r[3] for r in out)} negative contrasts across {len(rows)} window designs."

columns = ["Continuum","Windows","Positive","Negative","Minimum z","Maximum z"]
assert out and all(len(r) == len(columns) for r in out)
result = {
    "input": SOURCE,
    "input_git_blob": blob,
    "input_sha256": hashlib.sha256(payload).hexdigest(),
    "question": "Which continuum choice reverses the 4.3 µm contrast?",
    "method": "Group the 30 predeclared windows by continuum definition; calculate the count of positive and negative signed significances and the envelope of descriptive z.",
    "headline": headline,
    "columns": columns,
    "rows": out,
    "boundary": "Window combinations overlap and are not independent; this does not establish or exclude any molecule.",
}
print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
