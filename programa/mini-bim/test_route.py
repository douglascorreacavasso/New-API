import argparse,copy,json,sys,threading,urllib.request,urllib.error
from pathlib import Path
from route import *
p=argparse.ArgumentParser();p.add_argument("--pacto-file",required=True);p.add_argument("--output",required=True);a=p.parse_args()
d=Desk(a.pacto_file);checks={};rows=[]
for id,f in FIXTURES.items():
 r=d.run(id);b=baseline(f["input"]);rows.append({"fixture":id,"expected":f["expected"],"baseline":b,"candidate":r["status"]})
 checks["expected_"+id]=r["status"]==f["expected"]
 checks["receipt_"+id]=receipt_hash(r)==r["receipt_sha256"] and r["promoted"] is False
 checks["bounded_"+id]=r["attempts"]<=2
 if r["status"]!="qualified":checks["rollback_"+id]=r["rollback_preserved"]
 by=id
 if id=="alert":checks["typed_alert"]=r["typed_task"]["type"]=="gap_review" and r["trace"][0]["role"]=="ANF"
 if id=="echo":checks["echo_review"]=r["attempts"]==2 and any(t["decision"]=="review_required" for t in r["trace"])
 if id=="observation":checks["observation_no_promotion"]=r["status"]=="observed" and r["rollback_preserved"]
 if id=="critical":checks["critical_reject"]=not r["critical_pass"]
 if id=="echo_limit":checks["finite_unsolved"]=r["attempts"]==2 and r["status"]=="abstain"
bb=sum(x["baseline"]==x["expected"] for x in rows);cc=sum(x["candidate"]==x["expected"] for x in rows)
checks["paired_ab_gain"]=cc==len(rows) and cc>bb
checks["pacto_abstains"]=d.static["targets"]["gerente"]!="resolved"
for name,patch in [("type",{"coverage":True}),("bad_role",{"kind":"exec"}),("extra",{"command":"not permitted"}),("nan",{"coverage":float("nan")}),("gate_count",{"critical":[True]})]:
 x=copy.deepcopy(FIXTURES["happy"]["input"]);x.update(patch)
 try:route(x);checks["reject_"+name]=False
 except ValueError:checks["reject_"+name]=True
r=d.run("happy");rr=copy.deepcopy(r);rr["status"]="observed";checks["tamper_receipt"]=receipt_hash(rr)!=rr["receipt_sha256"]
try:d.run("not_authorized");checks["unknown_fixture"]=False
except ValueError:checks["unknown_fixture"]=True
s=server(d,0);th=threading.Thread(target=s.serve_forever,daemon=True);th.start();url=f"http://127.0.0.1:{s.server_address[1]}"
try:
 def post(origin):
  req=urllib.request.Request(url+"/api/run",data=b'{"fixture":"echo"}',headers={"Content-Type":"application/json","Origin":origin})
  return json.loads(urllib.request.urlopen(req,timeout=3).read())
 checks["http_real"]=post(url)["attempts"]==2
 try:post("http://invalid.invalid");checks["http_origin_rejected"]=False
 except urllib.error.HTTPError as e:checks["http_origin_rejected"]=e.code==403
finally:s.shutdown();s.server_close();th.join()
out={"checks":checks,"passed":sum(checks.values()),"total":len(checks),"ab":{"baseline":bb,"candidate":cc,"denominator":len(rows),"rows":rows},"scope":"Synthetic fixture A/B; baseline is explicit naive comparator, not measured historic BIM; no general program execution or promotion."}
print(json.dumps(out,ensure_ascii=False));Path(a.output).write_text(json.dumps(out,ensure_ascii=False,indent=2));assert all(checks.values())
