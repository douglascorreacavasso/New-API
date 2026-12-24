from contextlib import contextmanager
from http.client import HTTPConnection
import json
import threading
import time
import unittest

from server import LocalServer, Operation, object_schema, initial_operations


@contextmanager
def running(**options):
    with LocalServer(**options) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def request(server, method, path, body=None, headers=None, authorized=True):
    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
    if headers is None:
        headers = {}
    else:
        headers = headers.copy()
    if authorized:
        headers["Authorization"] = "Bearer " + server.token
    if body is not None:
        headers.setdefault("Content-Type","application/json")
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
    try:
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        mime = response.getheader("Content-Type")
        raw = response.read()
        return response.status, json.loads(raw) if "application/json" in mime else raw, response.headers
    finally:
        conn.close()


class ForjaTests(unittest.TestCase):
    def setUp(self):
        self.cm = running()
        self.s = self.cm.__enter__()
        self.addCleanup(self.cm.__exit__,None,None,None)

    def json(self, method, route, expected, data=None, **kw):
        code, res, h = request(self.s,method,route,data,**kw)
        self.assertEqual(code,expected,res)
        return res

    def job(self, op, payload):
        job = self.json("POST","/api/jobs",202,{"operation":op,"input":payload})
        return "/api/jobs/" + job["id"]

    def until(self,path, statuses):
        deadline = time.monotonic()+4
        while time.monotonic()<deadline:
            res = self.json("GET",path,200)
            if res["status"] in statuses:
                return res
            time.sleep(.01)
        self.fail("state timeout")

    def test_capabilities_and_openapi(self):
        caps = self.json("GET","/api/capabilities",200)["operations"]
        self.assertIn("fixture.check.batch", [o["id"] for o in caps])
        doc = self.json("GET","/openapi.json",200)
        self.assertEqual(doc["openapi"],"3.1.0")
        choices = doc["paths"]["/api/jobs"]["post"]["requestBody"]["content"]["application/json"]["schema"]["oneOf"]
        self.assertEqual([c["properties"]["operation"]["enum"][0] for c in choices],[o["id"] for o in caps])

    def test_token_and_origin(self):
        for path in ("/api/capabilities","/api/events","/openapi.json"):
            self.json("GET",path,401,authorized=False)
            self.json("GET",path,403,headers={"Origin":"https://example.invalid"})
            self.json("GET",path,403,headers={"Host":"localhost"})
        _,_,h = request(self.s,"GET","/api/events")
        self.assertEqual(h["Cache-Control"],"no-store")
        self.assertIsNone(h["Access-Control-Allow-Origin"])

    def test_input_validation(self):
        for bad in (True,0,81,1.2,"1"):
            self.json("POST","/api/jobs",422,{"operation":"fixture.check.batch","input":{"steps":bad}})
        self.json("POST","/api/jobs",422,{"operation":"fixture.check.batch","input":{"steps":2,"path":"nonfixture"}})
        self.json("POST","/api/jobs",400,b'{"operation":"a","operation":"b","input":{}}')
        self.json("POST","/api/jobs",400,b'{"operation":"a","input":{"x":NaN}}')
        self.json("POST","/api/jobs",404,{"operation":"shell.unknown","input":{}})
        self.json("POST","/api/jobs",413,b" "*16385)
        self.json("POST","/api/jobs",415,b"{}",headers={"Content-Type":"text/plain"})
        self.json("POST","/api/jobs",400,b"{}",headers={"Transfer-Encoding":"chunked"})

    def test_real_completion_and_rollback_conflict(self):
        p1=self.job("fixture.document.rename",{"title":"Anotação um"})
        r1=self.until(p1,["completed"])
        self.assertEqual(r1["result"]["title"],"Anotação um")
        p2=self.job("fixture.document.rename",{"title":"Anotação dois"})
        self.assertEqual(self.until(p2,["completed"])["result"]["fixture_revision"],2)
        self.json("POST",p1+"/rollback",409,{})
        r2=self.json("POST",p2+"/rollback",200,{})
        self.assertEqual((r2["status"],r2["result"]["title"]),("rolled_back","Anotação um"))
        self.json("POST",p2+"/rollback",409,{})
        read=self.job("fixture.document.read",{})
        self.assertEqual(self.until(read,["completed"])["result"],{"title":"Anotação um","fixture_revision":3})
        events=self.json("GET","/api/events",200)
        self.assertNotIn("Anotação",json.dumps(events,ensure_ascii=False))
        self.assertTrue(all(set(x)=={"seq","event","operation","job_id"} for x in events["events"]))

    def test_bounded_fifo_and_cooperative_cancel(self):
        first=self.job("fixture.check.batch",{"steps":80})
        self.until(first,["running"])
        rest=[self.job("fixture.check.batch",{"steps":1}) for _ in range(8)]
        self.json("POST","/api/jobs",429,{"operation":"fixture.check.batch","input":{"steps":1}})
        self.assertEqual(self.json("DELETE",rest[-1],200)["status"],"cancelled")
        self.json("DELETE",first,200)
        self.assertEqual(self.until(first,["cancelled"])["status"],"cancelled")
        for p in rest[:-1]:
            self.assertEqual(self.until(p,["completed"])["result"]["checks"],1)
        finished=[e["job_id"] for e in self.json("GET","/api/events",200)["events"] if e["event"]=="completed"]
        self.assertEqual(finished,[p.rsplit("/",1)[1] for p in rest[:-1]])

    def test_scoped_token(self):
        with running(scope=["fixture.document.read"]) as s:
            self.assertEqual([o["id"] for o in request(s,"GET","/api/capabilities")[1]["operations"]],["fixture.document.read"])
            self.assertEqual(request(s,"POST","/api/jobs",{"operation":"fixture.document.rename","input":{"title":"Banquinho"}})[0],403)

    def test_fixed_adapters_through_http(self):
        caps={o["id"]:o for o in self.json("GET","/api/capabilities",200)["operations"]}
        for op in ("hip.geometry.bounds", "hip.experience.consult", "motriz.catalog.provenance", "mrcf.native.triage"):
            fixture=caps[op]["schema"]["properties"]["fixture"]["enum"][0]
            j=self.job(op,{"fixture":fixture})
            done=self.until(j,["completed","failed"])
            self.assertIs(done["result"]["fresh"],False)
            self.json("POST","/api/jobs",422,{"operation":op,"input":{"fixture":"out-of-catalog"}})
        p=self.job("learning.contracts.demo",{})
        self.assertEqual(self.until(p,["completed","failed"])["result"]["mode"],"shadow-only")

    def test_failure_is_sanitized(self):
        def bad(p,c):
            raise RuntimeError("fixture-private diagnostic")
        with running(operations=initial_operations()+[Operation("fixture.failure.test","Falha",object_schema({}),bad)]) as s:
            p="/api/jobs/"+request(s,"POST","/api/jobs",{"operation":"fixture.failure.test","input":{}})[1]["id"]
            for _ in range(50):
                result=request(s,"GET",p)[1]
                if result["status"]=="failed":
                    break
                time.sleep(.01)
            self.assertEqual(result["error"]["code"],"operation_failed")
            self.assertNotIn("fixture-private",json.dumps(result))


if __name__ == "__main__":
    unittest.main()
