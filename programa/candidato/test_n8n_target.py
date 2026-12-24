import json,unittest,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from dataclasses import replace
from ccs_n8n_target import *
import server as api
from urllib.request import Request,build_opener,ProxyHandler
import time

ANCHOR={"id":"anchor","nodes":[],"connections":{},"settings":{}}
DRAFT={"name":"Fixture Draft","nodes":[{"id":"n1","name":"Manual","type":"n8n-nodes-base.manualTrigger","typeVersion":1,"position":[0,0],"parameters":{}}],"connections":{},"settings":{},"active":False}
CID="a"*64;IMAGE="b"*64;EXE="c"*64
def profile(runtime="npm",base="http://127.0.0.1:45678"):
 return Profile("project-test",runtime,base,"anchor",digest(graph(ANCHOR)),CID,IMAGE,"/tmp/test-n8n","/usr/bin/podman",EXE)
class Fake:
 def __init__(self):self.health="unreachable";self.ready="ok";self.answer="ok";self.current=ANCHOR;self.free=True;self.calls=[]
 def port_free(self):return self.free
 def get(self,path,authenticated=False):
  self.calls.append((path,authenticated))
  return (self.health,None) if path=="/healthz" else (self.ready,None) if path=="/healthz/readiness" else (self.answer,self.current)
class Cmd:
 def __init__(self):self.calls=[];self.running=False;self.mismatch=False;self.remote=False;self.error=False
 def call(self,a):
  self.calls.append(a)
  if self.error:raise OSError("fixture")
  if a[0]=="info":return json.dumps({"host":{"serviceIsRemote":self.remote,"security":{"rootless":True}}}).encode()
  if a[1]=="inspect":return json.dumps([{"Id":"d"*64 if self.mismatch else CID,"Image":"sha256:"+IMAGE,"Pod":"","Mounts":[{"Type":"bind","Source":"/tmp/test-n8n","Destination":"/home/node/.n8n","RW":True}],"HostConfig":{"Privileged":False,"PortBindings":{"5678/tcp":[{"HostIp":"127.0.0.1","HostPort":"45678"}]}},"State":{"Status":"running" if self.running else "exited","Running":self.running}}]).encode()
  if a==["container","start",CID]:self.running=True;return CID.encode()
  raise AssertionError(a)
class Cases(unittest.TestCase):
 def test_podman_start_and_idempotence(self):
  p=profile("podman");f=Fake();cmd=Cmd();driver=Podman(p,cmd.call)
  proof=preflight(p,f,driver);self.assertEqual(proof["action"],"start_existing")
  result=apply_start(p,f,driver,True,proof["digest"])
  self.assertEqual(result["state"],"start_requested");self.assertEqual(result["readback"]["runtime_state"],"running")
  with self.assertRaises(ValueError):apply_start(p,f,driver,True,proof["digest"])
  f.health="ok";new=preflight(p,f,driver);self.assertEqual(apply_start(p,f,driver,True,new["digest"])["state"],"already_running")
  self.assertEqual(cmd.calls.count(["container","start",CID]),1)
 def test_denied_and_stale(self):
  p=profile("podman");f=Fake();cmd=Cmd();d=Podman(p,cmd.call);r=preflight(p,f,d)
  with self.assertRaises(ValueError):apply_start(p,f,d,False,r["digest"])
  with self.assertRaises(ValueError):apply_start(p,f,d,True,"0"*64)
  self.assertFalse(cmd.running)
 def test_no_start_mismatch_error_remote(self):
  for attr in ("mismatch","error","remote"):
   p=profile("podman");f=Fake();cmd=Cmd();setattr(cmd,attr,True);d=Podman(p,cmd.call)
   r=preflight(p,f,d)
   self.assertEqual(r["action"],"none")
   with self.assertRaises(ValueError):apply_start(p,f,d,True,r["digest"])
   self.assertFalse(cmd.running)
 def test_port_in_use_or_http_service_blocks(self):
  p=profile("podman");f=Fake();cmd=Cmd();d=Podman(p,cmd.call)
  f.free=False;self.assertEqual(preflight(p,f,d)["action"],"none")
  f.free=True;f.health="http_error";self.assertEqual(preflight(p,f,d)["action"],"none")
 def test_healthy_readiness_and_anchor(self):
  p=profile();f=Fake();f.health="ok";f.ready="http_error"
  self.assertFalse(preflight(p,f)["connection_verified"]);self.assertEqual(len(f.calls),2)
  f.ready="ok";f.current={**ANCHOR,"id":"other"}
  self.assertEqual(preflight(p,f)["identity"],"mismatch")
 def test_external_no_launch(self):
  for kind in ("npm","docker","remote"):
   p=profile(kind,"https://n8n.example.invalid" if kind=="remote" else "http://127.0.0.1:45678");f=Fake();r=preflight(p,f)
   self.assertEqual(r["action"],"none")
   with self.assertRaises(ValueError):apply_start(p,f,None,True,r["digest"])
 def test_remote_scheme_and_injection(self):
  for url in ("http://example.com","https://u:pass@example.com","https://example.com?x=1","https://example.com/../x"):
   with self.assertRaises(ValueError):profile("remote",url)
  with self.assertRaises(ValueError):profile("npm","http://localhost:45678")
 def test_export_no_secret_active_wrong_confirmation(self):
  p=profile();f=Fake();f.health="ok";r=preflight(p,f)
  for wf in ({**DRAFT,"active":True},{**DRAFT,"nodes":[{"credentials":{}}]}):
   with self.assertRaises(ValueError):draft_bundle(p,f,wf,"ccs",1,r["digest"],True)
  with self.assertRaises(ValueError):draft_bundle(p,f,DRAFT,"ccs",1,r["digest"],False)
  b=draft_bundle(p,f,DRAFT,"ccs",1,r["digest"],True)
  self.assertEqual(b["deployment"],"not_sent");self.assertEqual(b["workflow_sha256"],digest(DRAFT));self.assertEqual(b["workflow"],DRAFT)
 def test_native_ccs_empty_metadata_preserved(self):
  p=profile();f=Fake();f.health="ok";r=preflight(p,f)
  draft={**DRAFT,"pinData":{},"tags":[]}
  b=draft_bundle(p,f,draft,"ccs",1,r["digest"],True)
  self.assertEqual(b["workflow"],draft)
  self.assertEqual(b["workflow_sha256"],digest(draft))
  for w in ({**draft,"pinData":{"node":[{"json":{"x":1}}]}},{**draft,"tags":[{"id":"x"}]},{**draft,"unknown":True}):
   with self.assertRaises(ValueError):draft_bundle(p,f,w,"ccs",1,r["digest"],True)
class LocalHTTP(unittest.TestCase):
 def setUp(self):
  self.seen=[];self.redirect=False;self.bad=False
  outer=self
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*_):pass
   def do_GET(self):
    key=self.headers.get("X-N8N-API-KEY");outer.seen.append((self.path,key is not None))
    if self.path=="/healthz" and outer.redirect:
     self.send_response(302);self.send_header("Location","/other");self.end_headers();return
    if self.path in ("/healthz","/healthz/readiness"):body={}
    elif self.path=="/api/v1/workflows/anchor" and key=="fixture-key" and not outer.bad:body=ANCHOR
    else:self.send_response(401);self.end_headers();return
    self.send_response(200);self.end_headers();self.wfile.write(canonical(body))
   def do_POST(self):raise AssertionError("forbidden")
  self.http=ThreadingHTTPServer(("127.0.0.1",0),Handler)
  self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
  self.p=profile("npm",f"http://127.0.0.1:{self.http.server_port}")
 def tearDown(self):self.http.shutdown();self.http.server_close();self.thread.join()
 def test_http_probe_auth_and_readiness(self):
  t=Transport(self.p,"fixture-key");proof=preflight(self.p,t)
  self.assertTrue(proof["connection_verified"])
  self.assertEqual(self.seen,[("/healthz",False),("/healthz/readiness",False),("/api/v1/workflows/anchor",True)])
  self.assertNotIn("fixture-key",json.dumps(proof))
 def test_no_redirect_or_secret_forwarding(self):
  self.redirect=True;proof=preflight(self.p,Transport(self.p,"fixture-key"))
  self.assertFalse(proof["connection_verified"]);self.assertEqual(self.seen,[("/healthz",False)])
 def test_http_unauthorized(self):
  self.bad=True;proof=preflight(self.p,Transport(self.p,"fixture-key"));self.assertEqual(proof["identity"],"unauthorized")
 def test_native_newapi_http_export(self):
  proof=preflight(self.p,Transport(self.p,"fixture-key"))
  s=session(api,self.p,"fixture-key",DRAFT,"ccs",2,EXPORT)
  th=threading.Thread(target=s.serve_forever,daemon=True);th.start()
  try:
   def req(path,body=None,auth=True):
    h={"Content-Type":"application/json"}
    if auth:h["Authorization"]="Bearer "+s.token
    with build_opener(ProxyHandler({})).open(Request(f"http://127.0.0.1:{s.server_port}"+path,data=None if body is None else canonical(body),headers=h),timeout=5) as r:return json.loads(r.read())
   with self.assertRaises(urllib.error.HTTPError):req("/api/capabilities",auth=False)
   caps=req("/api/capabilities")["operations"];self.assertEqual([o["id"] for o in caps],[EXPORT])
   j=req("/api/jobs",{"operation":EXPORT,"input":{"confirmed":True,"expected_digest":proof["digest"]}})
   for _ in range(100):
    r=req("/api/jobs/"+j["id"])
    if r["status"] not in ("queued","running"):break
    time.sleep(.03)
   self.assertEqual(r["status"],"completed");self.assertEqual(r["result"]["deployment"],"not_sent");self.assertEqual(r["result"]["workflow"],DRAFT)
   self.assertNotIn("fixture-key",json.dumps(r))
  finally:s.shutdown();s.server_close();th.join()
if __name__=="__main__":unittest.main(verbosity=2)
