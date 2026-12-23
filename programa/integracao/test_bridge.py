"""Actual fixture protocol tests: fixed author-owned Python/Node, no user files."""
import argparse,json,math,sys,threading,urllib.request,urllib.error,subprocess
from pathlib import Path
from bridge import Corridor,result_hash,canonical
from serve import new_server
def main():
 p=argparse.ArgumentParser();p.add_argument("--eco-root",type=Path,required=True);p.add_argument("--pacto-file",type=Path,required=True);p.add_argument("--out",type=Path,required=True);q=p.parse_args()
 c=Corridor(q.eco_root,q.pacto_file);checks={};receipts=[]
 checks["pacto_abstains_production"]=c.info()["pacto"]["state"]=="abstain"
 r=c.run([10,20,30,40],"normal");receipts.append(r)
 checks["actual_eco_node_numeric"]=r["state"]=="fixture_passed" and r["result"]["producer"]["mean"]==25 and r["result"]["consumer"]["mean_cm"]==2.5 and r["result"]["consumer"]["n"]==4
 checks["both_workers_and_guard_passed"]=all(v=="passed" for v in r["steps"].values())
 before=r["after_candidate_sha256"]
 for name,err in (("unit_mismatch","unit_mismatch"),("schema_error","schema_mismatch"),("pin_mismatch","artifact_pin"),("timeout","timeout"),("rollback","rollback_requested")):
  x=c.run([100,200],name);receipts.append(x)
  checks[name+"_blocked_and_rollback"]=x["state"]=="abstain" and x["error"]==err and x["rollback_preserved"] and x["after_candidate_sha256"]==before and not x["promoted"] and x["result"] is None
  if name in ("unit_mismatch","schema_error"):checks[name+"_node_not_called"]=x["steps"]["node"]=="blocked"
  if name=="pin_mismatch":checks["pin_no_worker_called"]=all(v=="blocked" for v in x["steps"].values())
  if name=="timeout":checks["timeout_actual_node_attempt"]=x["steps"]["eco"]=="passed" and x["steps"]["node"]=="failed"
  if name=="rollback":checks["rollback_after_both_workers"]=x["rollback_explicit"] and all(v=="passed" for v in x["steps"].values())
 bad=c.run([], "normal");checks["empty_input_abstains"]=bad["error"]=="input_schema" and all(v=="blocked" for v in bad["steps"].values())
 checks["receipt_hashes_all_exact"]=all(result_hash(x)==x["receipt_sha256"] for x in receipts)
 tampered=dict(r,state="promoted");checks["mutated_receipt_hash_differs"]=result_hash(tampered)!=r["receipt_sha256"]
 # Direct actual Node consumer independent negative tests, same fixed code and stdin.
 for k,j in (("unit",{"schema":"eco.summary.mm/1","version":"1.0.0","unit":"cm","mean":1,"n":2}),("schema",{"schema":"bad","version":"1.0.0","unit":"mm","mean":1,"n":2})):
  n=subprocess.run(["node",str(c.node)],input=canonical(j),capture_output=True,timeout=2)
  checks["direct_node_"+k+"_refused"]=n.returncode==2 and json.loads(n.stdout)["error"]==k+"_mismatch"
 # Actual loopback endpoint, no external network.
 server=new_server(c,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f"http://127.0.0.1:{server.server_address[1]}"
 try:
  with urllib.request.urlopen(url+"/api/contract",timeout=3) as response:checks["http_contract_real"]=json.load(response)["mode"]=="fixture_only"
  req=urllib.request.Request(url+"/api/run",data=canonical({"values":[8,12],"scenario":"normal"}),headers={"Content-Type":"application/json","Origin":url})
  with urllib.request.urlopen(req,timeout=5) as response:checks["http_real_fixture"]=json.load(response)["result"]["consumer"]["mean_cm"]==1
  req=urllib.request.Request(url+"/api/run",data=b'{}',headers={"Content-Type":"application/json","Origin":"https://invalid.example"})
  try:urllib.request.urlopen(req,timeout=3);checks["http_wrong_origin_rejected"]=False
  except urllib.error.HTTPError as e:checks["http_wrong_origin_rejected"]=e.code==403
 finally:server.shutdown();server.server_close()
 report={"checks":checks,"passed":all(checks.values()),"count":len(checks),"contract":c.info(),"receipts":receipts,"scope":"actual pinned ECO Python and fixed Node consumer using bounded JSON; temporary memory results only; no product promotion"}
 q.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
 print(json.dumps({"checks":checks,"count":len(checks),"passed":report["passed"],"receipt":r["receipt_sha256"],"consumer":r["result"]["consumer"],"pacto":c.info()["pacto"]["state"]},ensure_ascii=False))
 if not report["passed"]:raise SystemExit(1)
if __name__=="__main__":main()
