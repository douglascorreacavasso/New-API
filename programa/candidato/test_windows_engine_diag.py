import json,unittest,threading,time,urllib.request,urllib.error
import windows_engine_diag as d
from ccs_n8n import digest
class Tests(unittest.TestCase):
 def test_fixed_classifications(self):
  for pipe,process,finding in [('access_denied',None,'pinned_linux_pipe_access_denied'),('not_found',False,'linux_pipe_absent_backend_process_absent'),('not_found',True,'linux_pipe_absent_backend_process_present'),('available',True,'pipe_present_or_busy_prior_inspect_not_confirmed'),('busy',True,'pipe_present_or_busy_prior_inspect_not_confirmed')]:
   r=d.diagnosis(lambda:({'linux_engine':pipe},{},{'desktop_backend':process}))
   self.assertEqual(r['finding'],finding);self.assertFalse(r['engine_health_confirmed']);self.assertFalse(r['ready_for_telegram'])
 def test_scope_sanitized(self):
  r=d.diagnosis(lambda:({'linux_engine':'SECRET','other':'available'},{'name':'running','com.docker.service':'stopped'},{'desktop_backend':True,'OTHER':True}))
  self.assertNotIn('SECRET',json.dumps(r));self.assertEqual(r['pipe_status'],{})
  self.assertEqual(r['service_status'],{'com.docker.service':'stopped'});self.assertEqual(r['process_presence'],{'desktop_backend':True})
  self.assertEqual(r['receipt_sha256'],digest({k:v for k,v in r.items() if k!='receipt_sha256'}))
 def test_fixture_auth_and_scope(self):
  calls=[]
  def fixture():calls.append(1);return {'linux_engine':'available'},{'com.docker.service':'stopped'},{'desktop_backend':True}
  s=d.session(probe=fixture);thread=threading.Thread(target=s.serve_forever,daemon=True);thread.start()
  url=f'http://127.0.0.1:{s.server_port}'
  def req(route,data=None,auth=True):
   h={'Authorization':'Bearer '+s.token,'Content-Type':'application/json'} if auth else {'Content-Type':'application/json'}
   q=urllib.request.Request(url+route,data=None if data is None else json.dumps(data).encode(),headers=h)
   with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q,timeout=3) as r:return json.load(r)
  try:
   with self.assertRaises(urllib.error.HTTPError) as e:req('/api/capabilities',auth=False)
   self.assertEqual(e.exception.code,401)
   self.assertEqual(req('/api/capabilities')['operations'][0]['id'],d.OP)
   with self.assertRaises(urllib.error.HTTPError):req('/api/jobs',{'operation':d.OP,'input':{'pipe':'arbitrary'}})
   self.assertEqual(calls,[])
   j=req('/api/jobs',{'operation':d.OP,'input':{}})
   for i in range(50):
    r=req('/api/jobs/'+j['id'])
    if r['status'] not in ('queued','running'):break
    time.sleep(.02)
   self.assertEqual(r['status'],'completed');self.assertEqual(calls,[1]);self.assertFalse(r['result']['ready_for_telegram'])
  finally:s.shutdown();s.server_close();thread.join(timeout=3)
if __name__=='__main__':unittest.main()

