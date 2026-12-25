import pathlib,sys,time,json,statistics,math
D=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(D));import cognitive_api as c
from cognitive_api_wal import WalFullAdapter
assert c.sha(D/'PROOF.json')=='2a68e1653f64a3ba58e506303cf7f1194611907aee221b47052995b2bb8cd91a' and c.sha(D/'OVERHEAD.json')=='7b20a61ab7ed461d2503b97a7df6770822a5337e813d69c52f96a9fd32e2bd7d'
def audit(e,args):
 if e=='socket.connect' and (type(args[1]) is not tuple or args[1][0]!='127.0.0.1'):raise RuntimeError('offline')
 if e in ('os.system','subprocess.Popen'):raise RuntimeError('offline')
sys.addaudithook(audit)
def stats(xs):
 v=sorted(xs);return {'n':len(v),'p50_ms':statistics.median(v),'p95_ms':v[max(0,math.ceil(.95*len(v))-1)]}
cases=[{'goal':'validate','source':c.SOURCE,'contract':c.CONTRACT_HASH,'input':{'id':i,'quantity':4},'response':{'found':True,'name':'Wal-confirmation'}} for i in (33,37,41,43,47,53)]
plan={'schema':'newapi-wal-full-confirmation-r11','cases':len(cases),'scope':'new six synthetic TRAIN-only cases, no former holdout read or tuning','R1_proof_sha':c.sha(D/'PROOF.json'),'diagnostic_sha':c.sha(D/'OVERHEAD.json'),'durability':'WAL synchronous FULL, no change to authorization/native execution/final/graph','gates':'exact native, repeat native fresh and no duplicate graph credit, restart audit only, WAL warm p50/p95 each <= 0.8 of R1 DELETE, raw native baseline report, no NN or deployment'}
f=D/'WAL-PREREG.json';assert not f.exists();f.write_text(json.dumps(plan,sort_keys=True,indent=2),encoding='utf8')
out={}
for label,A in [('delete-R1',c.Adapter),('wal-full-R11',WalFullAdapter)]:
 p=D/(label+'-confirmation.sqlite');assert not p.exists();a=A(p);mode=a.db.execute('PRAGMA journal_mode').fetchone()[0];sync=a.db.execute('PRAGMA synchronous').fetchone()[0];assert sync==2;first=[];warm=[];native=[]
 try:
  for q in cases:
   t=time.perf_counter();r=a.native.operation({'kind':'validate'},q);native.append((time.perf_counter()-t)*1000);assert r['verified'] and r['summary']=={'input_valid':True,'response_valid':True,'valid':True}
  for q in cases:
   t=time.perf_counter();r=a.run(q);first.append((time.perf_counter()-t)*1000);assert r['ok'] and r['receipt']['native_calls']==1 and not r['receipt']['route_hit']
  x=a.status()
  for q in cases:
   t=time.perf_counter();r=a.run(q);warm.append((time.perf_counter()-t)*1000);assert r['ok'] and r['receipt']['native_calls']==1 and r['receipt']['route_hit']
  st=a.status();assert st['graph_nodes']==x['graph_nodes']==6 and a.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 finally:a.close()
 a=A(p);re=a.status();assert re['native_calls']==0 and re['graph_nodes']==st['graph_nodes'] and re['receipts']==st['receipts'];a.close()
 out[label]={'journal_mode':mode,'synchronous':sync,'native_raw':stats(native),'cold':stats(first),'warm':stats(warm),'restart_exact':True}
a=out['delete-R1']['warm'];b=out['wal-full-R11']['warm'];gates={'warm_p50_reduction20pct':b['p50_ms']<=.8*a['p50_ms'],'warm_p95_reduction20pct':b['p95_ms']<=.8*a['p95_ms'],'exact_and_durable':True}
r={'schema':'newapi-wal-full-confirmation-r11','prereg_sha':c.sha(f),'results':out,'gates':gates,'passed':all(gates.values()),'raw_native_faster':out['wal-full-R11']['native_raw']['p50_ms']<b['p50_ms'],'adapter_sha':c.sha(D/'cognitive_api_wal.py'),'candidate_only':True,'no_old_holdout_reused':True};p=D/'WAL-PROOF.json';assert not p.exists();p.write_text(json.dumps(r,sort_keys=True,indent=2),encoding='utf8');print(json.dumps(r),'SHA',c.sha(p),flush=True)
