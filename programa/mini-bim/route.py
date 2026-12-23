"""Declarative, deterministic mini-BIM router for synthetic fixtures only."""
import argparse,base64,copy,hashlib,importlib.util,json,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
HERE=Path(__file__).resolve().parent
PACTO_BLOB="6621bc5f0822e9a118e0f1ed3d00a7a95c4e060a"
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(x):return hashlib.sha256(canonical(x)).hexdigest()
def raw_sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def receipt_hash(r):return sha({k:v for k,v in r.items() if k!="receipt_sha256"})
CONTRACT=json.loads((HERE/"contract.json").read_bytes())
FIXTURES={x["id"]:x for x in json.loads((HERE/"fixtures.json").read_bytes())["cases"]}
ROLE={"analysis":"Analista","architecture":"Arquiteto","gap":"ANF","proposal":"Forja","laboratory":"Lab","quality":"Qualifica"}
def validate(x):
 if not isinstance(x,dict) or set(x)!={"alert","case","possible","kind","responses","critical","coverage","observation"}:raise ValueError("schema")
 if any(type(x[k]) is not bool for k in ("alert","case","possible","observation")) or x["kind"] not in ROLE:raise ValueError("type")
 if not isinstance(x["responses"],list) or not 1<=len(x["responses"])<=3 or any(v not in ("solution","echo","no_answer") for v in x["responses"]):raise ValueError("responses")
 if not isinstance(x["critical"],list) or len(x["critical"])!=3 or any(type(v) is not bool for v in x["critical"]):raise ValueError("critical")
 if type(x["coverage"]) not in (int,float) or not 0<=x["coverage"]<=1:raise ValueError("coverage")
 return x
def baseline(x):
 # Explicit naive comparator, not a claim about original BIM.
 validate(x)
 if not x["case"]:return "abstain"
 return "qualified" if x["responses"] else "abstain"
def route(x):
 validate(x);trace=[];attempts=0;task=None
 critical=all(x["critical"])
 def result(status,reason):
  return {"status":status,"reason":reason,"typed_task":task,"trace":trace,"attempts":attempts,"critical_pass":critical,"mar":{"score":1 if status=="qualified" else .5 if status=="observed" else 0,"unit":"fixture_score","learning":False},"promoted":False}
 if x["alert"] and not x["case"]:
  task={"type":"gap_review","role":"ANF","scope":"fixture_only"}
  trace.append({"role":"ANF","decision":"alert_to_typed_task"})
 elif x["case"]:
  task={"type":x["kind"],"role":ROLE[x["kind"]],"scope":"fixture_only"}
 else:
  trace.append({"role":"Gerente","decision":"no_case_no_alert"});return result("abstain","no_case")
 trace.append({"role":"Gerente","decision":"route_assigned","specialist":task["role"]})
 if not x["possible"]:
  trace.append({"role":"Guarda de Beco","decision":"capability_missing"});return result("abstain","impossible")
 # Always check critical gates before functional scoring.
 if not critical:
  trace.append({"role":"Qualifica","decision":"critical_gate_failed"});return result("abstain","critical_gate")
 for i in range(3):
  response=x["responses"][i] if i<len(x["responses"]) else "no_answer"
  trace.append({"role":task["role"],"decision":response})
  if response=="solution":
   trace.append({"role":"Guarda de Beco","decision":"solution_present_fixture"})
   break
  trace.append({"role":"Guarda de Beco","decision":"review_required","cause":response})
  if attempts>=CONTRACT["review_limit"]:return result("abstain","review_limit")
  attempts+=1;trace.append({"role":"Gerente","decision":"reroute_review","attempt":attempts})
 if x["coverage"]==1 and not x["observation"]:
  trace.append({"role":"Qualifica","decision":"fixture_qualified"});return result("qualified","all_gates_pass")
 if x["observation"] and x["coverage"]>=.5:
  trace.append({"role":"Qualifica","decision":"observation_only"});return result("observed","observation_only")
 trace.append({"role":"Qualifica","decision":"coverage_insufficient"});return result("abstain","coverage")
class Desk:
 def __init__(self,pacto_file):
  self.pacto_file=Path(pacto_file);p=self.pacto_file.read_bytes()
  if blob(p)!=PACTO_BLOB:raise ValueError("pacto_pin")
  spec=importlib.util.spec_from_file_location("pacto_pinned",self.pacto_file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  self.pacto_sha=raw_sha(p);self.contract_sha=sha(CONTRACT);self.source_sha=raw_sha(Path(__file__).read_bytes());self.fixture_sha=sha(FIXTURES);self.last=None;self.lock=threading.Lock()
  def artifact(path):
   b=path.read_bytes();return raw_sha(b),base64.b64encode(b).decode()
  a,ab=artifact(HERE/"contract.json");b,bb=artifact(Path(__file__))
  c={"nome":"ANF task fixture","versao":"1.0.0","categoria":"teste","descricao":"fixture adapter","entradas":[{"nome":"alert","tipo":"objeto","semantic":"alert.fixture/1"}],"saidas":[{"nome":"task","tipo":"objeto","semantic":"task.fixture/1"}]}
  d={"nome":"Gerente route fixture","versao":"1.0.0","categoria":"teste","descricao":"declarative fixture","entradas":[{"nome":"task","tipo":"objeto","semantic":"task.fixture/1"}],"saidas":[{"nome":"receipt","tipo":"objeto","semantic":"route.receipt/1"}]}
  cat=[{"id":"anf","runtime":"python","transport":"json-value/1","license":"autoral_fixture","artifact_sha256":a,"contract":c,"proofs":[],"requires":[]},{"id":"gerente","runtime":"python","transport":"json-value/1","license":"autoral_fixture","artifact_sha256":b,"contract":d,"proofs":[],"requires":[{"provider":"anf","min_version":"1.0.0","max_exclusive":"1.0.1","artifact_sha256":a,"contract_sha256":sha(c),"capability":"task","scope":"fixture_only","map":[{"from":"task","to":"task"}]}]}]
  self.static=m.evaluate({"catalog":cat,"artifact_blobs":{a:ab,b:bb},"targets":["gerente"]},trusted_receipts=[],allowed_licenses=[])
 def info(self):return {"mode":"fixture_only","contract":CONTRACT,"contract_sha256":self.contract_sha,"pacto_state":self.static["targets"]["gerente"],"pacto_receipt_sha256":self.static["receipt_sha256"]}
 def run(self,id):
  with self.lock:
   before=self.last
   if id not in FIXTURES:raise ValueError("fixture")
   if raw_sha(self.pacto_file.read_bytes())!=self.pacto_sha or raw_sha(Path(__file__).read_bytes())!=self.source_sha or sha(json.loads((HERE/"contract.json").read_bytes()))!=self.contract_sha:raise ValueError("pin")
   x=copy.deepcopy(FIXTURES[id]["input"]);r=route(x)
   if r["status"]=="qualified":self.last=sha(r)
   r.update({"schema":"newapi.mini_bim.receipt/1","fixture":id,"input_sha256":sha(x),"result_sha256":sha(r),"contract_sha256":self.contract_sha,"source_sha256":self.source_sha,"pacto_static_sha256":self.static["receipt_sha256"],"pacto_production_state":self.static["targets"]["gerente"],"before_candidate_sha256":before,"after_candidate_sha256":self.last,"rollback_preserved":r["status"]!="qualified" and self.last==before})
   r["receipt_sha256"]=receipt_hash(r);return r
ASSETS={"/":("index.html","text/html"),"/mesa.css":("mesa.css","text/css"),"/mesa.js":("mesa.js","text/javascript")}
def server(desk,port):
 class H(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def send(self,status,data,mime):
   self.send_response(status);self.send_header("Content-Type",mime+"; charset=utf-8");self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Security-Policy","default-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'");self.end_headers();self.wfile.write(data)
  def j(self,status,d):self.send(status,canonical(d),"application/json")
  def allowed(self):return self.headers.get("Host")==f"127.0.0.1:{self.server.server_address[1]}"
  def do_GET(self):
   if not self.allowed():return self.j(403,{"error":"local_host"})
   if self.path=="/api/contract":return self.j(200,desk.info())
   if self.path in ASSETS:
    n,m=ASSETS[self.path];return self.send(200,(HERE/n).read_bytes(),m)
   return self.j(404,{"error":"route"})
  def do_POST(self):
   if not self.allowed() or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_address[1]}":return self.j(403,{"error":"local_origin"})
   if self.path!="/api/run":return self.j(404,{"error":"route"})
   try:
    n=int(self.headers.get("Content-Length","0"))
    if not 0<n<=1024 or self.headers.get("Content-Type")!="application/json" or self.headers.get("Transfer-Encoding"):raise ValueError()
    r=json.loads(self.rfile.read(n))
    if not isinstance(r,dict) or set(r)!={"fixture"} or not isinstance(r["fixture"],str):raise ValueError()
    return self.j(200,desk.run(r["fixture"]))
   except (ValueError,TypeError,KeyError):return self.j(400,{"error":"fixture_or_schema_or_pin"})
 return HTTPServer(("127.0.0.1",port),H)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--pacto-file",type=Path,required=True);p.add_argument("--port",type=int,default=8771);a=p.parse_args();s=server(Desk(a.pacto_file),a.port)
 print(f"Ready http://127.0.0.1:{s.server_address[1]}",flush=True)
 try:s.serve_forever()
 except KeyboardInterrupt:pass
 finally:s.server_close()
