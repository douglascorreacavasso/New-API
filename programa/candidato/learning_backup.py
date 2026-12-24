"""Lossless private backup and verified restore of the existing in-memory EvidenceGraph.
Never scans for user files; caller chooses an authorized empty destination.
Offline, no operational effects. No actual user data included in tests.
"""
import hashlib,json,os,re
from pathlib import Path
from learning import EvidenceGraph
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(x):return hashlib.sha256(canonical(x)).hexdigest()
def snapshot(graph):
    # The predecessor retains tombstones even after rollback. Preserve them exactly.
    data={"schema":"newapi.learning.backup/1","edges":graph.snapshot()["edges"],"seen":sorted(graph._seen),"proofs":sorted(graph._proofs)}
    return {"data":data,"sha256":sha(data)}
def export_new(graph,path):
    blob=canonical(snapshot(graph))
    # Exclusive creation: never overwrite an existing export or installation.
    fd=os.open(Path(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:f.write(blob);f.flush();os.fsync(f.fileno())
    return hashlib.sha256(blob).hexdigest()
def restore(path,expected_file_sha256,verify):
    # Trusted source digest must have been recorded during authorized acquisition.
    with open(path,"rb") as f:blob=f.read(2_000_001)
    if len(blob)>2_000_000 or hashlib.sha256(blob).hexdigest()!=expected_file_sha256:raise ValueError("backup_digest")
    obj=json.loads(blob);d=obj["data"]
    if set(obj)!={"data","sha256"} or obj["sha256"]!=sha(d) or set(d)!={"schema","edges","seen","proofs"} or d["schema"]!="newapi.learning.backup/1":raise ValueError("backup_schema")
    if any(not isinstance(d[k],list) or len(d[k])>2048 for k in ("edges","seen","proofs")):raise ValueError("backup_size")
    for k in ("seen","proofs"):
        if not all(isinstance(x,str) and re.fullmatch("[a-f0-9]{64}",x) for x in d[k]) or len(set(d[k]))!=len(d[k]):raise ValueError("backup_tombstones")
    if len(d["seen"])!=len(d["proofs"]):raise ValueError("backup_tombstones")
    candidate=EvidenceGraph(verify)
    for e in d["edges"]:
        if not candidate.record(e):raise ValueError("unverified_event")
    if not candidate._seen<=set(d["seen"]) or not candidate._proofs<=set(d["proofs"]):raise ValueError("backup_tombstones")
    candidate._seen=set(d["seen"]);candidate._proofs=set(d["proofs"])
    if snapshot(candidate)!=obj:raise ValueError("backup_roundtrip")
    return candidate

