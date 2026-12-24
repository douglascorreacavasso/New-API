"""Fixed ECO→Node proof corridor. Only authorized, pinned source; no generic execution."""
import base64,hashlib,importlib.util,json,math,subprocess,sys,threading
from pathlib import Path
HERE=Path(__file__).resolve().parent
ECO_SHA="1e6472f392426431f388c0f0b1fdb1ce8bbfdbe93d09870c5796054801f13281"
CONTRACT_SHA="9ebe35f0c8e3c0a980f76acb40d48647aaa3927d458fac74bf38d67a0c68811f"
PACTO_GIT_BLOB="6621bc5f0822e9a118e0f1ed3d00a7a95c4e060a"
SCENARIOS={"normal","unit_mismatch","schema_error","timeout","pin_mismatch","rollback"}
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(x):return hashlib.sha256(canonical(x)).hexdigest()
def file_sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def git_blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def result_hash(r):return sha({k:v for k,v in r.items() if k!="receipt_sha256"})
def fields(contract,side,name,semantic):
 for f in contract[side]:
  if f["nome"]==name:f["semantic"]=semantic
class Corridor:
 def __init__(self,eco_root,pacto_file):
  self.eco=(Path(eco_root)/"motor.py").resolve();self.eco_contract=(Path(eco_root)/"motor.json").resolve()
  self.pacto_path=Path(pacto_file).resolve();self.node=(HERE/"node-consumer.cjs").resolve()
  self.lock=threading.Lock();self.last=None;self.assert_sources()
  pbytes=self.pacto_path.read_bytes()
  if git_blob(pbytes)!=PACTO_GIT_BLOB:raise ValueError("PACTO pin")
  spec=importlib.util.spec_from_file_location("pacto_pinned",self.pacto_path);self.pacto=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.pacto)
  self.node_sha=file_sha(self.node);self.worker_sha=file_sha(HERE/"eco-worker.py");self.pacto_sha=file_sha(self.pacto_path)
  self.schema={"schema":"newapi.eco.bridge/1","version":"1.0.0","producer":{"motor":"ECO","version":"0.1.0","source_sha256":ECO_SHA,"contract_sha256":CONTRACT_SHA,"worker_sha256":self.worker_sha,"runtime":"Python"},"consumer":{"function":"convert","version":"1.0.0","source_sha256":self.node_sha,"runtime":"Node"},"input":{"schema":"newapi.eco.input/1","unit":"mm","max_values":64,"max_abs":1000000},"edge":{"schema":"eco.summary.mm/1","unit":"mm","fields":["mean","n","schema","unit","version"]},"output":{"schema":"newapi.length.summary/1","unit":"cm","fields":["mean_cm","n","schema","unit","version"]},"scope":"authorized synthetic fixture only; no activation"}
  self.contract_hash=sha(self.schema)
  self.static=self.pacto_preview()
 def assert_sources(self):
  if file_sha(self.eco)!=ECO_SHA or file_sha(self.eco_contract)!=CONTRACT_SHA:raise ValueError("ECO source or contract pin")
 def pacto_preview(self):
  # A typed overlay for fixture adapter, never a claim that original ECO contract exports these units.
  def art(p):b=p.read_bytes();return hashlib.sha256(b).hexdigest(),base64.b64encode(b).decode()
  a,ab=art(self.eco);b,bb=art(self.node)
  ac={"nome":"ECO fixture adapter","versao":"0.1.0","categoria":"teste","descricao":"adapter scope only","entradas":[{"nome":"values","tipo":"lista_numeros","semantic":"length.mm/1"}],"saidas":[{"nome":"summary","tipo":"objeto","semantic":"eco.summary.mm/1"}]}
  bc={"nome":"Node conversion fixture","versao":"1.0.0","categoria":"teste","descricao":"fixed conversion","entradas":[{"nome":"summary","tipo":"objeto","semantic":"eco.summary.mm/1"}],"saidas":[{"nome":"summary_cm","tipo":"objeto","semantic":"newapi.length.summary/1"}]}
  cat=[{"id":"eco","runtime":"python","transport":"json-value/1","license":json.loads(self.eco_contract.read_text(encoding="utf8")).get("licenca"),"artifact_sha256":a,"contract":ac,"proofs":[],"requires":[]},
       {"id":"converter","runtime":"node","transport":"json-value/1","license":"autoral_fixture","artifact_sha256":b,"contract":bc,"proofs":[],"requires":[{"provider":"eco","min_version":"0.1.0","max_exclusive":"0.1.1","artifact_sha256":a,"contract_sha256":sha(ac),"capability":"summary","scope":"fixture_only","map":[{"from":"summary","to":"summary"}]}]}]
  return self.pacto.evaluate({"catalog":cat,"artifact_blobs":{a:ab,b:bb},"targets":["converter"]},trusted_receipts=[],allowed_licenses=[])
 def info(self):
  return {"contract":self.schema,"contract_sha256":self.contract_hash,"pacto":{"engine_sha256":self.pacto_sha,"state":self.static["targets"]["converter"],"sha256":self.static["receipt_sha256"],"nodes":self.static["nodes"]},"mode":"fixture_only"}
 def _call(self,cmd,obj,timeout):
  data=canonical(obj)
  r=subprocess.run(cmd,input=data,capture_output=True,timeout=timeout)
  if len(r.stdout)>8192:return None,"output_size"
  try:j=json.loads(r.stdout)
  except (ValueError,UnicodeError):return None,"invalid_response"
  if r.returncode or not isinstance(j,dict) or j.get("error"):return None,j.get("error","worker_error") if isinstance(j,dict) else "worker_error"
  return j,None
 def run(self,values,scenario):
  with self.lock:
   before=self.last
   steps={"eco":"blocked","contract":"blocked","node":"blocked"};result=None;err=None;stage=None;roll=False
   request={"schema":"newapi.eco.input/1","version":"1.0.0","unit":"mm","values":values}
   try:
    if not isinstance(scenario,str) or scenario not in SCENARIOS or not isinstance(values,list) or not 1<=len(values)<=64 or any(type(x) not in (int,float) or abs(x)>1e6 or not math.isfinite(x) for x in values):raise ValueError("input_schema")
    self.assert_sources()
    if file_sha(self.node)!=self.node_sha or file_sha(HERE/"eco-worker.py")!=self.worker_sha or file_sha(self.pacto_path)!=self.pacto_sha or scenario=="pin_mismatch":raise ValueError("artifact_pin")
    stage="eco";a,e=self._call([sys.executable,"-I","-B",str(HERE/"eco-worker.py"),str(self.eco)],request,2.0)
    if e:raise ValueError(e)
    steps["eco"]="passed";stage="contract"
    if scenario=="unit_mismatch":a["unit"]="cm"
    if scenario=="schema_error":a["schema"]="wrong"
    # Real schema guard before Node invocation; no consumer called when fields incompatible.
    if set(a)!={"schema","version","unit","mean","n"} or a["schema"]!="eco.summary.mm/1" or a["version"]!="1.0.0":raise ValueError("schema_mismatch")
    if a["unit"]!="mm":raise ValueError("unit_mismatch")
    if type(a["mean"]) not in (int,float) or not math.isfinite(a["mean"]) or type(a["n"]) is not int or not 1<=a["n"]<=64:raise ValueError("value_mismatch")
    steps["contract"]="passed";stage="node"
    b,e=self._call(["node",str(self.node)],a,0.001 if scenario=="timeout" else 2.0)
    if e:raise ValueError(e)
    if set(b)!={"schema","version","unit","mean_cm","n"} or b["schema"]!="newapi.length.summary/1" or b["version"]!="1.0.0" or b["unit"]!="cm" or b["n"]!=a["n"] or type(b["mean_cm"]) not in (int,float) or not math.isfinite(b["mean_cm"]) or abs(b["mean_cm"]-a["mean"]/10)>1e-9:raise ValueError("output_contract")
    steps["node"]="passed"
    if scenario=="rollback":roll=True;raise ValueError("rollback_requested")
    result={"producer":a,"consumer":b};stage=None
   except subprocess.TimeoutExpired:err="timeout";steps[stage]="failed" if stage else "blocked"
   except (ValueError,OSError) as e:
    err=str(e) if isinstance(e,ValueError) else "worker_unavailable"
    if stage and steps[stage]!="passed":steps[stage]="failed"
   # Memory transaction: only a fully accepted temporary candidate updates last; no files written.
   success=err is None
   if success:self.last=sha(result)
   record={"schema":"newapi.integration.receipt/1","contract_sha256":self.contract_hash,"pacto_static_sha256":self.static["receipt_sha256"],"scenario":scenario if isinstance(scenario,str) and scenario in SCENARIOS else "invalid","state":"fixture_passed" if success else "abstain","error":err,"steps":steps,"input_sha256":sha(request) if not err=="input_schema" else None,"result":result if success else None,"result_sha256":self.last if success else None,"before_candidate_sha256":before,"after_candidate_sha256":self.last,"rollback_preserved":not success and self.last==before,"rollback_explicit":roll,"promoted":False}
   record["receipt_sha256"]=result_hash(record);return record
