import pathlib,sys,time,json,statistics,sqlite3,math
D=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(D));import cognitive_api as c
def stats(xs):v=sorted(xs);return {'n':len(v),'p50_ms':statistics.median(v),'p95_ms':v[max(0,math.ceil(.95*len(v))-1)]}
class Meter:
 def __init__(self,db):self.db=db;self.commits=[]
 def commit(self):
  t=time.perf_counter();self.db.commit();self.commits.append((time.perf_counter()-t)*1000)
 def __getattr__(self,k):return getattr(self.db,k)
def audit(e,args):
 if e=='socket.connect' and (type(args[1]) is not tuple or args[1][0]!='127.0.0.1'):raise RuntimeError('offline')
 if e in ('os.system','subprocess.Popen'):raise RuntimeError('offline')
sys.addaudithook(audit)
cases=[{'goal':'validate','source':c.SOURCE,'contract':c.CONTRACT_HASH,'input':{'id':i,'quantity':2},'response':{'found':True,'name':'Timing-only'}} for i in (13,17,19,23,29,31)]
out={}
for mode in ('delete','wal'):
 p=D/('overhead-'+mode+'.sqlite');assert not p.exists();a=c.Adapter(p);actual=a.db.execute('PRAGMA journal_mode='+mode).fetchone()[0];a.db.execute('PRAGMA synchronous=FULL');sync=a.db.execute('PRAGMA synchronous').fetchone()[0];assert actual==mode and sync==2
 meter=Meter(a.db);a.db=meter;lat=[];cold=[];commits_by_req=[]
 try:
  for case in cases:
   n=len(meter.commits);t=time.perf_counter();r=a.run(case);cold.append((time.perf_counter()-t)*1000);assert r['ok'] and r['receipt']['result']['native_results'][0]['summary']['valid'];commits_by_req.append(sum(meter.commits[n:]))
  first=a.status()
  for case in cases:
   n=len(meter.commits);t=time.perf_counter();r=a.run(case);lat.append((time.perf_counter()-t)*1000);assert r['ok'] and r['receipt']['route_hit'];commits_by_req.append(sum(meter.commits[n:]))
  last=a.status();assert last['graph_nodes']==first['graph_nodes'];assert a.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 finally:a.close()
 b=c.Adapter(p);restart=b.status();assert restart['graph_nodes']==last['graph_nodes'] and restart['receipts']==last['receipts'] and restart['native_calls']==0;b.close()
 out[mode]={'journal_mode':actual,'synchronous':sync,'cold':stats(cold),'warm':stats(lat),'commits':stats(meter.commits),'total_commit_time_by_req':stats(commits_by_req),'warm_commit_by_req':stats(commits_by_req[len(cases):]),'restart_exact':True}
r={'schema':'newapi-overhead-diagnostic-r1','scope':'six fresh synthetic training-only fixtures per mode, exact durability FULL, no holdout retune, no stable promotion','results':out,'conclusion':'diagnostic only, candidate change not applied','source_unchanged':True};f=D/'OVERHEAD.json';assert not f.exists();f.write_text(json.dumps(r,sort_keys=True,indent=2),encoding='utf8');print(json.dumps(r),'SHA',c.sha(f),flush=True)
