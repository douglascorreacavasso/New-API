import pathlib,re,subprocess,sys,unittest,http.client,json
SERVER=pathlib.Path(__file__).resolve().parents[1]/'server.py'
class HTTPBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=subprocess.Popen([sys.executable,'-B',str(SERVER)],stdout=subprocess.PIPE,text=True)
        cls.addClassCleanup(cls.p.stdout.close)
        cls.addClassCleanup(cls.p.wait,5)
        cls.addClassCleanup(cls.p.terminate)
        cls.port=int(re.search('127.0.0.1:(\\d+)',cls.p.stdout.readline())[1])
        cls.token=cls.p.stdout.readline().strip().rsplit(' ',1)[-1]
    def request(self,method,path,body=None,auth=True):
        h={'Content-Type':'application/json'}
        if auth:h['Authorization']='Bearer '+self.token
        c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=4)
        try:
            c.request(method,path,None if body is None else json.dumps(body),h)
            r=c.getresponse()
            return r.status,r.read(),dict(r.getheaders())
        finally:c.close()
    def test_capabilities_token(self):
        self.assertEqual(self.request('GET','/api/capabilities',auth=False)[0],401)
        code,body,headers=self.request('GET','/api/capabilities')
        self.assertEqual(code,200)
        self.assertNotIn(self.token.encode(),body)
        self.assertNotIn('access-control-allow-origin',{k.lower() for k in headers})
    def test_unsupported_operation_readonly_failure(self):
        s,body,_=self.request('POST','/api/jobs',dict(operation='no-such-operation',input={}))
        self.assertIn(s,{400,403,404,422})
        self.assertNotIn(self.token.encode(),body)
    def test_openapi_local(self):
        self.assertEqual(self.request('GET','/openapi.json')[0],200)
