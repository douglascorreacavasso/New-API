import unittest,threading,time,json
from pathlib import Path
from rip_cloner_api import *
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.provider=NativeReport.installed();cls.client=Client(cls.provider)
    def test_real_report(self):
        r=self.client.report([{"path":"resources.pak","size":12},{"path":"app/main.js","size":22}])
        self.assertEqual(r["platform"],"Electron");self.assertEqual(r["totalFiles"],2);self.assertEqual(r["totalBytes"],34)
        self.assertTrue(r["fresh"]);self.assertTrue(r["native_called"]);self.assertFalse(r["admitted_for_development"])
        self.assertEqual(r["newapi_receipt"]["state"],"completed");self.assertNotIn("path",json.dumps(r))
    def test_paths(self):
        for path in ("../outside.exe","C:/a.exe","/a.exe","a/../b.exe","nerael/asset.bin","secret.txt","a\\b"):
            with self.subTest(path=path),self.assertRaises((ValueError,PermissionError)):metadata([{"path":path,"size":1}])
    def test_shapes(self):
        for x in ([],[{"path":"a.exe","size":True}],[{"path":"a.exe","size":-1}],[{"path":"a.exe","size":1,"data":"raw"}],
                  [{"path":"a.exe","size":1},{"path":"A.exe","size":1}],[{"path":"a.exe","size":1}]*65):
            with self.subTest(x=x),self.assertRaises((ValueError,PermissionError)):metadata(x)
    def test_scope(self):
        with self.assertRaises(PermissionError):self.client.report([{"path":"a.exe","size":1}],"other")
    def test_cancel(self):
        ctx=type("C",(),{"cancel":threading.Event()})();ctx.cancel.set()
        with self.assertRaises(ValueError):self.provider.run({"request_id":"megavisi-phase1","files":[{"path":"a.exe","size":1}]},ctx)
    def test_token_and_schema(self):
        with LocalServer(operations=[self.provider.operation()],scope={OP}) as sv:
            th=threading.Thread(target=sv.serve_forever,daemon=True);th.start()
            try:
                st,_=self.client.request(sv,"GET","/api/capabilities",auth=False);self.assertIn(st,(401,403))
                st,_=self.client.request(sv,"POST","/api/jobs",{"operation":"shell.exec","input":{}});self.assertEqual(st,404)
                st,_=self.client.request(sv,"POST","/api/jobs",{"operation":OP,"input":{"request_id":"megavisi-phase1","files":[{"path":"a.exe","size":1}],"command":"calc"}});self.assertEqual(st,422)
            finally:sv.shutdown();th.join(5)
    def test_no_arbitrary_source(self):
        with self.assertRaises((PermissionError,OSError)):NativeReport(Path(__file__).resolve(),self.provider.module)
    def test_distinct_newapi_receipt(self):
        items=[{"path":"a.exe","size":1}]
        a=self.client.report(items);b=self.client.report(items)
        self.assertEqual(a["input_sha256"],b["input_sha256"])
        self.assertNotEqual(a["newapi_receipt"]["job_id"],b["newapi_receipt"]["job_id"])
        self.assertNotEqual(a["newapi_receipt"]["receipt_id"],b["newapi_receipt"]["receipt_id"])
if __name__=="__main__":unittest.main()
