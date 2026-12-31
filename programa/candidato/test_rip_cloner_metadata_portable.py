"""Portable fixture for metadata and real LocalServer routing; does not run RIP."""
import json
import threading
import unittest
from rip_cloner_api import Client, OP, SCHEMA, Operation, LocalServer, metadata, canonical, sha

class FixtureProvider:
    def __init__(self):self.calls=[]
    def operation(self):
        def report(dto,ctx):
            safe=metadata(dto["files"])
            self.calls.append(safe)
            return {"schema":"rip-clone-report/1","request_id":dto["request_id"],
                    "input_sha256":sha(canonical(safe)), "native_called":False,
                    "admitted_for_development":False,"proof_scope":"supplied_metadata_only",
                    "source_changes":0, "totalFiles":len(safe),
                    "totalBytes":sum(f["size"] for f in safe)}
        return Operation(OP,"Synthetic metadata-only fixture",SCHEMA,report,mutates=False)

class Tests(unittest.TestCase):
    def test_normal(self):
        files=[{"path":"assets/Café.crt","size":12},{"path":"app/main.js","size":22}]
        self.assertEqual(metadata(files),files)
    def test_reserved_names(self):
        for path in ("CON", "Aux.txt","a/PRN.png","COM1.dat","LPT9","nul.png","COM¹.mdl","ｃｏｎ.txt","CON .txt"):
            with self.subTest(path=path),self.assertRaises(ValueError):
                metadata([{"path":path,"size":0}])
    def test_trailing_period(self):
        for path in ("main.js.","a./b.js","dir/.", "a．"):
            with self.subTest(path=path),self.assertRaises((ValueError,PermissionError)):
                metadata([{"path":path,"size":0}])
    def test_protected_compatibility(self):
        for path in ("ｎｅｒａｅｌ/log.txt","ｓｅｃｒｅｔ.txt","ｃｒｅｄｅｎｃｉａｉｓ.txt"):
            with self.subTest(path=path),self.assertRaises(PermissionError):
                metadata([{"path":path,"size":0}])
    def test_alias_deduplication(self):
        for a,b in (("A.js","a.js"),("App/main.js","Ａpp/main.js"),("file1.js","file¹.js"),("Straße.js","STRASSE.js")):
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):
                metadata([{"path":a,"size":1},{"path":b,"size":1}])
    def test_existing_scope_and_shape(self):
        for files in ([],[{"path":"C:/x.exe","size":1}],[{"path":"../x.exe","size":1}],[{"path":"a","size":True}],[{"path":"a","size":1,"data":"x"}]):
            with self.subTest(files=files),self.assertRaises((ValueError,PermissionError)):
                metadata(files)
    def test_real_loopback_fixture_receipt(self):
        p=FixtureProvider();c=Client(p);files=[{"path":"app/main.js","size":22}]
        r=c.report(files)
        self.assertEqual(r["totalBytes"],22)
        self.assertEqual(r["input_sha256"],sha(canonical(files)))
        self.assertEqual(r["newapi_receipt"]["operation"],OP)
        self.assertEqual(r["newapi_receipt"]["result_sha256"],sha(canonical({k:v for k,v in r.items() if k!="newapi_receipt"})))
        self.assertFalse(r["native_called"]);self.assertEqual(p.calls,[files])
        self.assertNotIn("app/main.js",json.dumps(r))
    def test_reject_before_provider(self):
        p=FixtureProvider();c=Client(p)
        with self.assertRaises(ValueError):c.report([{"path":"a.","size":1}])
        with self.assertRaises(PermissionError):c.report([{"path":"a.js","size":1}],"other")
        self.assertEqual(p.calls,[])
    def test_real_loopback_schema_and_token(self):
        p=FixtureProvider();c=Client(p)
        with LocalServer(operations=[p.operation()],scope={OP}) as sv:
            th=threading.Thread(target=sv.serve_forever,daemon=True);th.start()
            try:
                status,_=c.request(sv,"GET","/api/capabilities",auth=False)
                self.assertIn(status,(401,403))
                status,_=c.request(sv,"POST","/api/jobs",{"operation":OP,"input":{"request_id":"megavisi-phase1","files":[{"path":"a.js","size":1}],"command":"test"}})
                self.assertEqual(status,422)
            finally:sv.shutdown();th.join(5)
        self.assertEqual(p.calls,[])

if __name__=="__main__":unittest.main()
