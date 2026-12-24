import unittest,threading,http.client,time,json
from unittest.mock import patch
from types import SimpleNamespace
import server,ccs_n8n as c
class R3Integration(unittest.TestCase):
 def test_status_without_real_n8n_or_key(self):
  calls=[]
  def offline():
   calls.append('mock')
   return {'verified':False}
  s=c.status_session(offline)
  self.run_status(s,calls,404)
 def test_status_scope_when_editor_flag_forced(self):
  calls=[]
  def offline():
   calls.append('mock')
   return {'verified':False}
  api=SimpleNamespace(Operation=server.Operation,object_schema=server.object_schema,LocalServer=lambda *a,**kw:server.LocalServer(*a,**kw,enable_contract_editor=True))
  s=c.status_session(offline,api)
  self.run_status(s,calls,403)
 def run_status(self,s,calls,editor_code):
  t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
  def call(method,path,data=None,auth=True,headers=None):
   h=dict(headers or {})
   if auth:h['Authorization']='Bearer '+s.token
   if data is not None:h['Content-Type']='application/json'
   conn=http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=3)
   try:
    conn.request(method,path,body=None if data is None else json.dumps(data),headers=h)
    r=conn.getresponse();b=r.read();return r.status,json.loads(b) if 'application/json' in r.getheader('Content-Type','') else b
   finally:conn.close()
  try:
   with patch.object(c,'n8n_get',side_effect=AssertionError('external forbidden')) as remote:
    self.assertEqual(call('GET','/api/capabilities',auth=False)[0],401)
    status,cap=call('GET','/api/capabilities');self.assertEqual(status,200)
    self.assertEqual({op['id'] for op in cap['operations']},{c.STATUS})
    self.assertEqual(call('GET','/api/contracts-editor')[0],editor_code)
    self.assertEqual(call('POST','/api/contracts-editor/commit',{})[0],editor_code)
    self.assertNotEqual(call('POST','/api/jobs',{'operation':c.VERIFY,'input':{}})[0],202)
    status,j=call('POST','/api/jobs',{'operation':c.STATUS,'input':{}});self.assertEqual(status,202)
    for _ in range(50):
     _,result=call('GET','/api/jobs/'+j['id'])
     if result['status'] not in ('queued','running'):break
     time.sleep(.03)
    receipt=result['result'];self.assertFalse(receipt['health']);self.assertFalse(receipt['ready_for_telegram'])
    self.assertEqual(receipt['receipt_sha256'],c.digest({k:v for k,v in receipt.items() if k!='receipt_sha256'}))
    self.assertEqual(calls,['mock']);remote.assert_not_called()
  finally:s.shutdown();s.server_close();t.join(3)
if __name__=='__main__':unittest.main()

