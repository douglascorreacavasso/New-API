
import json, sys, threading, http.client, socket, math, subprocess
from pathlib import Path
from bridge import Corridor,result_hash,canonical
from serve import new_server
d=Path(__file__).resolve().parent
c=Corridor(d/'eco',d/'pacto.py')
good=c.run([99,101],"normal")
assert good["state"]=="fixture_passed" and good["result"]["consumer"]["mean_cm"]==10
pin=good["after_candidate_sha256"]
results={}
for name, vals, scenario in (
    ("huge_positive",[10**1000],"normal"),
    ("huge_negative",[-10**1000],"normal"),
    ("boolean",[True],"normal"),
    ("beyond_limit",[1000001],"normal"),
    ("NaN",[float("nan")],"normal"),
    ("infinity",[float("inf")],"normal"),
    ("invalid_scenario_dict",[1],{}),
    ("invalid_scenario_nonfinite",[1],float("nan")),
    ("unknown_name",[1],"unknown"),
):
 try:
  r=c.run(vals,scenario)
  results[name]={"passed":r["state"]=="abstain" and r["error"]=="input_schema" and r["rollback_preserved"] and r["after_candidate_sha256"]==pin and result_hash(r)==r["receipt_sha256"] and all(x=="blocked" for x in r["steps"].values()),"state":r["state"],"error":r["error"]}
 except Exception as e: results[name]={"passed":False,"exception":type(e).__name__,"error":str(e)}
# Real positive numeric boundary verifies no valid behavior was lost.
r=c.run([1000000,-1000000],"normal");results["valid_boundary"]={"passed":r["state"]=="fixture_passed" and r["result"]["consumer"]["mean_cm"]==0}
# Use actual HTTP route; no external network, only localhost.
server=new_server(c,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
port=server.server_address[1]
try:
 for name, values in (("http_huge_number",[10**1000]),("http_huge_negative",[-10**1000]),("http_valid",[8,12])):
  conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
  try:
   conn.request("POST","/api/run",body=json.dumps({"values":values,"scenario":"normal"}),headers={"Content-Type":"application/json","Origin":f"http://127.0.0.1:{port}"})
   rsp=conn.getresponse();record=json.loads(rsp.read());results[name]={"passed":rsp.status==200 and (record.get("state")=="fixture_passed" and record["result"]["consumer"]["mean_cm"]==1 if name=="http_valid" else record.get("state")=="abstain" and record.get("error")=="input_schema" and record.get("rollback_preserved") and result_hash(record)==record.get("receipt_sha256")),"status":rsp.status,"state":record.get("state")}
  except Exception as e:results[name]={"passed":False,"exception":type(e).__name__,"error":str(e)}
  finally:conn.close()
finally:server.shutdown();server.server_close()
# Direct actual pinned ECO worker independently tests the second changed file.
for n in (10**1000,-10**1000,1000000):
 key="worker_huge_positive" if n>1e6 else "worker_huge_negative" if n<-1e6 else "worker_valid"
 r=subprocess.run([sys.executable,"-I","-B",str(d/"eco-worker.py"),str(d/"eco/motor.py")],input=json.dumps({"schema":"newapi.eco.input/1","version":"1.0.0","unit":"mm","values":[n]}),text=True,capture_output=True,timeout=3)
 try: obj=json.loads(r.stdout)
 except ValueError: obj={}
 results[key]={"passed":r.returncode==0 and obj.get("mean")==1000000 and obj.get("n")==1 if key=="worker_valid" else r.returncode==2 and obj=={"error":"eco_contract_or_source"} and "Traceback" not in r.stderr,"exit_code":r.returncode,"response":obj,"unhandled_traceback":"Traceback" in r.stderr}
print(json.dumps(results,ensure_ascii=False))
if "--strict" in sys.argv and not all(x["passed"] for x in results.values()):raise SystemExit(1)
