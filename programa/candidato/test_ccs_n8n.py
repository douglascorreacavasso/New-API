import hashlib,json,tempfile,threading,time,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import ccs_n8n as c
from learning import EvidenceGraph
from learning_backup import snapshot,export_new,restore
H="a"*64
K="synthetic-test-key"
def healthy():
    return dict(verified=True,address="127.0.0.1",port=5679,container_id=H,digest=H,state="running",health=True)
NODES=[{"name":"Start","credentials":{"telegramApi":{"id":"cred-1","name":"fixture"}}}]
CONNS={"Start":{"main":[[]]}}
WORKFLOW={"id":"w-1","active":False,"nodes":NODES,"connections":CONNS}
HASH=c.digest({"nodes":NODES,"connections":CONNS})
CREDS={"telegramApi":"cred-1"}
def get(kind,ident):
    if (kind,ident)==("workflows","w-1"):return WORKFLOW
    if (kind,ident)==("credentials","cred-1"):return {"type":"telegramApi","id":"cred-1","data":{"secret":K}}
    raise AssertionError("out of scope")
class Verify(unittest.TestCase):
    def test_readback(self):
        r=c.verify(healthy,get,"w-1",HASH,CREDS)
        self.assertTrue(r["draft_verified"]);self.assertFalse(r["ready_for_telegram"]);self.assertNotIn(K,json.dumps(r))
        self.assertEqual(r["graph_sha256"],HASH);self.assertEqual(r["credential_status"]["telegramApi"]["id"],"cred-1")
        self.assertEqual(r,c.verify(healthy,get,"w-1",HASH,CREDS));self.assertEqual(r["receipt_sha256"],c.digest({k:v for k,v in r.items() if k!="receipt_sha256"}))
    def test_offline_no_get(self):
        def no(*a):self.fail("network should be blocked")
        for p in (lambda:{"verified":False},lambda:{**healthy(),"health":False},lambda:{**healthy(),"state":"exited"},lambda:{**healthy(),"port":5678}):
            self.assertFalse(c.verify(p,no,"w-1",HASH,CREDS)["draft_verified"])
    def test_wrong_graph(self):
        self.assertFalse(c.verify(healthy,get,"w-1","b"*64,CREDS)["draft_verified"])
    def test_wrong_credential(self):
        self.assertFalse(c.verify(healthy,get,"w-1",HASH,{"telegramApi":"cred-2"})["draft_verified"])
        self.assertFalse(c.verify(healthy,lambda k,i: get(k,i) if k=="workflows" else {"id":i,"type":"other"},"w-1",HASH,CREDS)["draft_verified"])
    def test_destination_shift(self):
        p=iter([healthy(),{**healthy(),"digest":"b"*64}])
        self.assertFalse(c.verify(lambda:next(p),get,"w-1",HASH,CREDS)["draft_verified"])
    def test_actual_readonly_http_transport(self):
        from http.server import HTTPServer,BaseHTTPRequestHandler
        seen=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                seen.append((self.command,self.path,self.headers.get("X-N8N-API-KEY")==K))
                kind,ident=self.path.split("/")[-2:]
                data=json.dumps(get(kind,ident)).encode()
                self.send_response(200);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
        fake=HTTPServer(("127.0.0.1",0),Handler)
        t=threading.Thread(target=fake.serve_forever,daemon=True);t.start()
        try:
            with patch.object(c,"PORT",fake.server_port):
                preflight=lambda:{**healthy(),"port":fake.server_port}
                r=c.verify(preflight,lambda kind,ident:c.n8n_get(K,kind,ident),"w-1",HASH,CREDS)
                self.assertTrue(r["draft_verified"])
                self.assertEqual(seen,[("GET","/api/v1/workflows/w-1",True),("GET","/api/v1/credentials/cred-1",True)])
                self.assertNotIn(K,json.dumps(r))
        finally:fake.shutdown();fake.server_close();t.join(timeout=2)
    def test_active_graph_not_ready(self):
        r=c.verify(healthy,lambda k,i: {**get(k,i),"active":True} if k=="workflows" else get(k,i),"w-1",HASH,CREDS)
        self.assertEqual(r["status"],"verified");self.assertFalse(r["draft_verified"]);self.assertFalse(r["ready_for_telegram"])
    def test_http_entrypoint(self):
        with patch.object(c,"n8n_get",side_effect=lambda key,kind,ident:get(kind,ident)) as mock:
            server=c.session(healthy,K,"w-1",HASH,CREDS);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url=f"http://127.0.0.1:{server.server_port}"
            def call(route,body=None,auth=True):
                h={"Authorization":"Bearer "+server.token,"Content-Type":"application/json"} if auth else {"Content-Type":"application/json"}
                q=urllib.request.Request(url+route,data=None if body is None else json.dumps(body).encode(),headers=h)
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q,timeout=3) as resp:return json.load(resp)
            def submit(operation,input):
                j=call("/api/jobs",{"operation":operation,"input":input})
                for _ in range(50):
                    r=call("/api/jobs/"+j["id"])
                    if r["status"] not in ("queued","running"):return r
                    time.sleep(.02)
                self.fail("job timed out")
            try:
                self.assertEqual({o["id"] for o in call("/api/capabilities")["operations"]},{c.STATUS,c.VERIFY})
                with self.assertRaises(urllib.error.HTTPError) as e:call("/api/capabilities",auth=False)
                self.assertEqual(e.exception.code,401)
                self.assertTrue(submit(c.STATUS,{})["result"]["health"])
                self.assertTrue(submit(c.VERIFY,{"workflow_id":"w-1","expected_graph_sha256":HASH})["result"]["draft_verified"])
                self.assertEqual(mock.call_count,2)
                self.assertEqual(submit(c.VERIFY,{"workflow_id":"w-2","expected_graph_sha256":HASH})["status"],"failed")
                self.assertEqual(mock.call_count,2)
                with self.assertRaises(urllib.error.HTTPError):submit(c.VERIFY,{"workflow_id":"w-1","expected_graph_sha256":HASH,"key":K})
                self.assertNotIn(K,json.dumps(call("/api/events")))
            finally:server.shutdown();server.server_close();thread.join(timeout=2)
class Backup(unittest.TestCase):
    def test_roundtrip_and_no_overwrite(self):
        a={"id":"1"*64,"receipt":"2"*64,"contract":"test","condition":"normal","candidate":"strict","family":"demo","success":True}
        b={**a,"id":"3"*64,"receipt":"4"*64}
        check=lambda e:e in (a,b)
        g=EvidenceGraph(check);self.assertTrue(g.record(a));self.assertTrue(g.record(b));self.assertTrue(g.rollback(1))
        before=snapshot(g)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"original.json";h=export_new(g,path);raw=path.read_bytes()
            with self.assertRaises(FileExistsError):export_new(g,path)
            restored=restore(path,h,check);self.assertEqual(snapshot(restored),before)
            self.assertFalse(restored.record(b));self.assertEqual(snapshot(g),before)
            self.assertEqual(path.read_bytes(),raw);self.assertEqual(snapshot(restore(path,h,check)),before)
            with self.assertRaises(ValueError):restore(path,"b"*64,check)
            with self.assertRaises(ValueError):restore(path,h,lambda _:False)
if __name__=="__main__":unittest.main()

