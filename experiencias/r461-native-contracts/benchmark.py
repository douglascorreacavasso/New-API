import os,sys,pathlib,json,hashlib,time,statistics,sqlite3,threading
os.environ.update({'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','HF_HUB_OFFLINE':'1'})
D=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(D));import cognitive_api as c
def save(p,v):
 assert not p.exists();p.write_text(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=True),encoding='utf8')
base={'source':c.SOURCE,'contract':c.CONTRACT_HASH}
def req(i,o):return {**base,'goal':'validate','input':i,'response':o}
def out(f,n):return {'found':f,'name':n}
# Expected flags independently enumerated from fixed schema, no use of native validator for labels.
train=[(req({'id':1},out(True,'Item')),True,True),(req({'id':100,'quantity':5},out(False,'')),True,True),(req({'id':22,'quantity':1},out(True,'A')),True,True),(req({'id':0},out(True,'Item')),False,True),(req({'id':101},out(True,'Item')),False,True),(req({'id':True},out(True,'Item')),False,True),(req({'id':4,'quantity':6},out(True,'Item')),False,True),(req({'id':4,'quantity':0},out(True,'Item')),False,True),(req({'id':4},out(1,'Item')),True,False),(req({'id':4},out(True,'A'*33)),True,False),(req({'id':4,'extra':1},out(True,'Item')),False,True),(req({'quantity':1},out(True,'Item')),False,True),({**base,'goal':'compare_generate'},None,None)]
hold=[(req({'id':7},out(False,'Hold')),True,True),(req({'id':91,'quantity':3},out(True,'B')),True,True),(req({'id':2,'quantity':4},out(False,'Z'*32)),True,True),(req({'id':-2},out(True,'X')),False,True),(req({'id':200},out(False,'M')),False,True),(req({'id':False},out(False,'M')),False,True),(req({'id':9,'quantity':True},out(False,'M')),False,True),(req({'id':9},out(False,'Z'*34)),True,False),(req({'id':9},{'found':False}),True,False),(req({'id':9},{'found':False,'name':'M','extra':1}),True,False),(req({},out(True,'M')),False,True),(req({'id':'str'},out(True,'M')),False,True)]
bad=[{'goal':'validate','source':'0'*64,'contract':c.CONTRACT_HASH,'input':{},'response':{}},{**base,'goal':'unknown'},{**base,'goal':'compare_generate','url':'https://example.invalid'},{**base,'goal':'validate','input':{'id':1,'path':'outside'},'response':out(True,'X')},{**base,'goal':'validate','input':{'id':1},'response':out(True,'bad/uri')},None]
assert not {c.digest(x[0]) for x in train}&{c.digest(x[0]) for x in hold}
plan={'schema':'newapi-r461-native-prereg-r1','source':c.SOURCE,'contract':c.CONTRACT_HASH,'train':len(train),'holdout':len(hold),'negative_typed':len(bad),'oracle':'manual exact flag labels of fixed native fixture; diff independent declared changed operation; generated SHA digest and local-only marker; no generated execution','gates':{'all_expected_exact':True,'negative_no_native_or_graph':True,'holdout_never_graph':True,'repeat_native_fresh':True,'restart_audit_only':True,'warm_p50_less_than_cold':True,'warm_p95_less_than_cold':True,'native_baseline_reported':True,'native_perf_no_claim_if_slower':True,'no_neural_integrated':True},'fixtures_digest':c.digest([train,hold,bad]),'benchmark':'native HTTP raw baseline + oracle on same typed fixtures; candidate cold first, warm exact replay with native fresh; report p50/p95 end-to-end; no performance gain if slower native','candidate_only':True}
save(D/'PREREG.json',plan);print('prereg',c.sha(D/'PREREG.json'),flush=True)
# no external socket, file writes only candidate DB; no subprocess/OS commands.
def guard(ev,args):
 if ev=='socket.connect':
  addr=args[1]
  if not isinstance(addr,tuple) or addr[0]!='127.0.0.1':raise RuntimeError('offline benchmark')
 if ev in ('os.system','subprocess.Popen'):raise RuntimeError('offline benchmark')
sys.addaudithook(guard)
def exact(results,expected):
 q,iv,ov=expected
 if q['goal']=='validate':
  x=results[0];return x['verified'] and x['status']==200 and x['summary']=={'input_valid':iv,'response_valid':ov,'valid':iv and ov}
 return len(results)==2 and [x['kind'] for x in results]==['diff','generate'] and all(x['verified'] for x in results) and results[0]['summary']=={'added':[],'removed':[],'changed':[c.OP]} and results[1]['summary']['network_execution'] is False
def stats(x):
 x=sorted(x);return {'n':len(x),'p50_ms':statistics.median(x),'p95_ms':x[max(0,__import__('math').ceil(.95*len(x))-1)]}
A=None;B=None;path=D/'qa-graph.sqlite';assert not path.exists();cold=[];warm=[];raw=[];holdtimes=[];evidence=[]
try:
 A=c.Adapter(path);B=c.NativeSession()
 # baseline first, same fixture cases including composition.
 for ex in train:
  q=ex[0];start=time.perf_counter();steps=['validate'] if q['goal']=='validate' else ['diff','generate'];r=[B.operation({'kind':k},q) for k in steps];raw.append((time.perf_counter()-start)*1000);assert exact(r,ex)
 for i,ex in enumerate(train):
  start=time.perf_counter();r=A.run(ex[0],partition='train');cold.append((time.perf_counter()-start)*1000);assert r['ok'] and not r['receipt']['route_hit'] and exact(r['receipt']['result']['native_results'],ex);evidence.append({'i':i,'partition':'train','receipt':r['receipt']['id'],'result_digest':r['receipt']['final']['resultDigest']})
 s1=A.status()
 for ex in train:
  n=A.native.native_calls;start=time.perf_counter();r=A.run(ex[0],partition='train');warm.append((time.perf_counter()-start)*1000);assert r['ok'] and r['receipt']['route_hit'] and exact(r['receipt']['result']['native_results'],ex) and A.native.native_calls-n==len(r['receipt']['trace'])
 s2=A.status();assert s2['graph_nodes']==s1['graph_nodes']
 for i,ex in enumerate(hold):
  start=time.perf_counter();r=A.run(ex[0],partition='holdout');holdtimes.append((time.perf_counter()-start)*1000);assert r['ok'] and r['category']=='holdout' and not r['receipt']['route_hit'] and exact(r['receipt']['result']['native_results'],ex);evidence.append({'i':i,'partition':'holdout','receipt':r['receipt']['id'],'result_digest':r['receipt']['final']['resultDigest']})
 s3=A.status();assert s3['graph_nodes']==s2['graph_nodes']
 before=A.native.native_calls
 for q in bad:
  r=A.run(q);assert not r['ok'] and r['native_calls']==0
 assert A.native.native_calls==before and A.status()['graph_nodes']==s3['graph_nodes']
 # rule unknown and contradictory facts never authorize.
 unknown=A.factory.policy({'typed':[],'local_only':[True]},'qa_task');conflict=A.factory.policy({'typed':[True,False],'local_only':[True]},'qa_task');assert not unknown['approved'] and not conflict['approved'] and unknown['facts']['typed']!= 'falso'
 shortlist=A.shortlist('validate',1.,1.,2.);assert shortlist and all(x['score']>0 for x in shortlist)
 # corruption of persisted plan body rejected before native dispatch, then restore candidate row.
 row=A.db.execute('SELECT key,body FROM plans ORDER BY key LIMIT 1').fetchone();A.db.execute('UPDATE plans SET body=? WHERE key=?',('{"revision":"bad"}',row[0]));A.db.commit();q=next(x[0] for x in train+hold if A.db.execute('SELECT plan_key FROM routes WHERE route=?',(A.route_key(x[0]),)).fetchone()[0]==row[0]);n=A.native.native_calls
 try:A.run(q);raise AssertionError('tamper accepted')
 except (AssertionError,KeyError) as e:
  if str(e)=='tamper accepted':raise
 assert A.native.native_calls==n;A.db.execute('UPDATE plans SET body=? WHERE key=?',(row[1],row[0]));A.db.commit()
 # Native session restart initializes only synthetic fixtures. Interrupted job marker is not replayed.
 A.db.execute("INSERT INTO jobs VALUES('simulated-interruption','queued',?)",(row[0],));A.db.commit();s4=A.status();A.close();A=None;B.close();B=None
 A=c.Adapter(path);s5=A.status();assert s5['native_calls']==0 and s5['graph_nodes']==s4['graph_nodes'] and s5['receipts']==s4['receipts'] and s5['plans']==s4['plans'] and s5['interrupted']==1
 r=A.run(train[0][0]);assert r['ok'] and r['receipt']['route_hit'] and r['receipt']['native_calls']==1 and A.status()['graph_nodes']==s5['graph_nodes']
 assert A.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 # native browser-facing editor asset through genuine local HTTP (not GUI/desktop homologation)
 import http.client
 h=http.client.HTTPConnection('127.0.0.1',A.native.s.server_port,timeout=3)
 try:h.request('GET','/contracts-editor');res=h.getresponse();body=res.read();assert res.status==200 and b'contracts-editor.js' in body
 finally:h.close()
 finalstatus=A.status();A.close();A=None
except:
 if A:A.close()
 if B:B.close()
 raise
timing={'raw_native':stats(raw),'cold_candidate':stats(cold),'warm_candidate':stats(warm),'holdout_candidate':stats(holdtimes)}
gates={'all_expected_exact':True,'negative_no_native_or_graph':True,'holdout_never_graph':True,'repeat_native_fresh':True,'restart_audit_only':True,'warm_p50_less_than_cold':timing['warm_candidate']['p50_ms']<timing['cold_candidate']['p50_ms'],'warm_p95_less_than_cold':timing['warm_candidate']['p95_ms']<timing['cold_candidate']['p95_ms'],'native_baseline_reported':True,'no_neural_integrated':True}
out={'schema':'newapi-r461-native-proof-r1','prereg_sha':c.sha(D/'PREREG.json'),'source':c.SOURCE,'adapter_sha':c.sha(D/'cognitive_api.py'),'native_source_pins':c.native_pins,'factory_revision':s5['factory_revision'],'train_cases':len(train),'holdout_cases':len(hold),'typed_negatives':len(bad),'counterproofs':{'unknown':unknown,'conflict':conflict,'tampered_plan_rejected':True,'interrupted_not_replayed':True},'timing':timing,'gates':gates,'passed':all(gates.values()),'candidate_faster_than_raw_p50':timing['warm_candidate']['p50_ms']<timing['raw_native']['p50_ms'],'status_before_restart':s4,'status_after_restart':s5,'status_final':finalstatus,'evidence':evidence,'shortlist':shortlist,'desktop':'native HTML route 200 only, GUI not exercised','nn':'not preexisting integrated; conditional, no training/promotion','production_active':False,'network_external':False};save(D/'PROOF.json',out);print(json.dumps({k:v for k,v in out.items() if k not in ('evidence','shortlist','counterproofs')}),'SHA',c.sha(D/'PROOF.json'),flush=True)
