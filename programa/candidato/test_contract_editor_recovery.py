"""Portable synthetic integration tests for the opt-in recovery editor."""
import copy,hashlib,threading,unittest,tempfile,importlib.util
from http.client import HTTPConnection
from pathlib import Path
import server
from contract_editor_recovery import digest
ROOT='/api/contracts-editor'
TOKEN='synthetic-unit-test-token'
class EditorTests(unittest.TestCase):
    def setUp(self):
        self.s=server.LocalServer(token=TOKEN,enable_contract_editor=True)
        self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start()
    def tearDown(self):
        self.s.shutdown();self.t.join(4);self.s.server_close()
    def call(self,m,path,data=None,raw=None,headers=None,auth=True):
        h=dict(headers or {})
        if auth:h['Authorization']='Bearer '+TOKEN
        if raw is not None or data is not None:h['Content-Type']='application/json'
        conn=HTTPConnection('127.0.0.1',self.s.server_port,timeout=4)
        try:
            conn.request(m,path,body=raw if raw is not None else server.encode(data) if data is not None else None,headers=h)
            r=conn.getresponse();b=r.read();return r.status,server.decode(b) if 'application/json' in r.getheader('Content-Type','') else b
        finally:conn.close()
    def fixture(self):return self.call('GET',ROOT)[1]['fixture']
    def commit(self,doc,n):return self.call('POST',ROOT+'/commit',{'contract_id':'synthetic-catalog','expected_revision':n,'contract':doc})
    def versions(self):
        a=self.fixture();b=copy.deepcopy(a);b['info']['version']='1.1.0'
        b['paths']['/fixture/catalog']['post']['requestBody']['content']['application/json']['schema']['properties']['quantity']={'type':'integer','minimum':1,'maximum':5}
        self.assertEqual(self.commit(a,0)[0],201);self.assertEqual(self.commit(b,1)[0],201);return a,b
    def test_native_boundary(self):
        self.assertEqual(self.call('GET',ROOT,auth=False)[0],401)
        self.assertEqual(self.call('GET',ROOT,headers={'Host':'example.invalid'})[0],403)
        self.assertEqual(self.call('GET',ROOT,headers={'Origin':'http://example.invalid'})[0],403)
        self.assertEqual(self.call('POST',ROOT+'/commit',raw=b'{"x":1,"x":2}')[0],400)
    def test_versions_cas_and_diff(self):
        a,b=self.versions()
        self.assertEqual(self.commit(a,0)[0],409)
        self.assertTrue(self.commit(b,2)[1]['unchanged'])
        v1=self.call('GET',ROOT+'/contracts/synthetic-catalog/versions/1')[1]
        self.assertEqual(v1['contract'],a);self.assertEqual(v1['sha256'],digest(a))
        d=self.call('POST',ROOT+'/diff',{'contract_id':'synthetic-catalog','from_revision':1,'to_revision':2})[1]
        self.assertEqual(d['changed'],['fixture.editor.lookup'])
    def test_contract_refuses_external_and_closed_schema(self):
        a=self.fixture();a['servers']=[{'url':'https://example.invalid'}];self.assertEqual(self.commit(a,0)[0],422)
        a=self.fixture();a['paths']['/fixture/catalog']['post']['requestBody']['content']['application/json']['schema']['additionalProperties']=True
        self.assertEqual(self.commit(a,0)[0],422)
    def test_generated_client_real_import_and_validation(self):
        self.versions()
        s,g=self.call('POST',ROOT+'/generate',{'contract_id':'synthetic-catalog','revision':2,'language':'python'})
        self.assertEqual(s,200);self.assertFalse(g['network_execution'])
        self.assertEqual(hashlib.sha256(g['source'].encode()).hexdigest(),g['client_sha256'])
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'client.py';path.write_text(g['source'],encoding='utf8',newline='\n')
            spec=importlib.util.spec_from_file_location('synthetic_client_fixture',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
            self.assertEqual(m.prepare('fixture.editor.lookup',{'id':2,'quantity':3})['path'],'/fixture/catalog')
            self.assertEqual(m.invoke('fixture.editor.lookup',{'id':2},lambda req:{'found':True,'name':'Item'}),{'found':True,'name':'Item'})
            with self.assertRaises(ValueError):m.invoke('fixture.editor.lookup',{'id':True},lambda req:{'found':True,'name':'Item'})
            with self.assertRaises(ValueError):m.invoke('fixture.editor.lookup',{'id':2},lambda req:{'found':1,'name':'Item'})
    def test_experience_sanitized(self):
        self.versions()
        x={'contract_id':'synthetic-catalog','revision':2,'operation':'fixture.editor.lookup','input':{'id':1},'response':{'found':True,'name':'SYNTHETIC_VALUE'}}
        status,result=self.call('POST',ROOT+'/validate',x);self.assertEqual(status,200);self.assertTrue(result['valid']);self.assertFalse(result['service_called'])
        ev=self.call('GET',ROOT+'/experience')[1];self.assertNotIn('SYNTHETIC_VALUE',str(ev));self.assertFalse(ev['content_logged'])
if __name__=='__main__':unittest.main()
