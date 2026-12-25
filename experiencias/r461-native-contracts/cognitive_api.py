"""New API R461 domain adapter, native pinned synthetic editor only. No external operations or neural claims."""
import os,sys,pathlib,json,hashlib,sqlite3,threading,time,math,importlib.util,http.client,secrets
import numpy as np
D=pathlib.Path(__file__).resolve().parent;N=D/'native';F=D/'factory-sources';sys.path.insert(0,str(N))
import server,contract_editor_recovery as native
canonical=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':'))
digest=lambda x:hashlib.sha256(canonical(x).encode()).hexdigest()
sha=lambda p:hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
assert hashlib.sha1(b'blob '+str((D/'PORTABLE-CONTRACT.json').stat().st_size).encode()+b'\0'+(D/'PORTABLE-CONTRACT.json').read_bytes()).hexdigest()=='2719b5ec994a81a503c03db02a23886ee58e9b0f'
native_pins={'server.py':'ba45c9cf06da484a3917868fe9a41106e1dfb71f','contract_editor_recovery.py':'a03afa6e39bc2ed3d4035d91ba12b9c23b52cba3','learning.py':'511081d7cf8e956dc7f40d327cd57e25fef389d6'}
for k,v in native_pins.items():
 b=(N/k).read_bytes();assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==v
SOURCE=digest(native_pins)
ROOT='/api/contracts-editor'
# fixed synthetic contract only: independent oracle below targets exact schema, no external documents.
FIX1=native.fixture();FIX2=json.loads(canonical(FIX1));FIX2['info']['version']='1.1.0';FIX2['paths']['/fixture/catalog']['post']['requestBody']['content']['application/json']['schema']['properties']['quantity']={'type':'integer','minimum':1,'maximum':5}
CONTRACT_HASH=digest(FIX2)
OP='fixture.editor.lookup'
def oracle_validate(inp,res):
 iv=type(inp) is dict and set(inp)<= {'id','quantity'} and 'id' in inp and type(inp['id']) is int and 1<=inp['id']<=100 and ('quantity' not in inp or type(inp['quantity']) is int and 1<=inp['quantity']<=5)
 ov=type(res) is dict and set(res)=={'found','name'} and type(res['found']) is bool and type(res['name']) is str and 0<=len(res['name'])<=32
 return {'input_valid':iv,'response_valid':ov,'valid':iv and ov}
def load_factory(name,rel,aliases=None):
 previous={k:sys.modules.get(k) for k in (aliases or {})}
 try:
  for k,v in (aliases or {}).items():sys.modules[k]=v
  spec=importlib.util.spec_from_file_location('newapi_factory_'+name,F/rel);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m
 finally:
  for k,v in previous.items():
   if v is None:sys.modules.pop(k,None)
   else:sys.modules[k]=v
class Factory:
 def __init__(self,db):
  pins=json.loads((F/'manifest.json').read_text())
  for f in pins:
   p=(F/f['dest']).resolve();b=p.read_bytes();assert p.is_relative_to(F.resolve()) and hashlib.sha256(b).hexdigest()==f['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==f['blob']
  self.revision=digest(pins);self.db=db;self.pins=pins
  mrc=load_factory('mrc','receita/mrc.py');fab=load_factory('fab','receita/fabrica.py',{'mrc':mrc})
  self.v31=load_factory('v31','receita/receitas_v31.py',{'fabrica':fab});self.v32=load_factory('v32','receita/receitas_v32.py',{'fabrica':fab,'receitas_v31':self.v31})
  self.formula=load_factory('formula','formula/engine.py');self.rules=load_factory('rules','regras/mre.py');self.meta=load_factory('meta','meta/evolucao.py');self.meta.setup(db);self.compiled=None
 def stage(self,f,fn,res):return {'factory':f,'operation':fn,'result':res,'revision':self.revision}
 def policy(self,facts,action):
  R=self.rules;req=tuple((k,True) for k in sorted(facts));rule=R.Regra('newapi-qa-'+action,(req,),f'permitir:{action}',1,'validado');m=R.MotorRegras();m.autorizar(rule)
  obs=[R.Observacao(k,v,'local-typed-newapi-adapter') for k,xs in facts.items() for v in xs];dec=m.decidir([rule],obs,action);values={k:R.valor_fato(obs,k).value for k in facts}
  return {'decision':dec,'facts':values,'approved':dec=='permitido' and all(v=='verdadeiro' for v in values.values()),'ruleSha':rule.assinatura()}
 def form(self,step):
  if step['kind']!='diff':return {'skipped':True,'reason':'native schema/client validation has no pinned scalar formula'}
  if self.compiled is None:self.compiled=self.formula.compile_expr('end-start',['start','end'])
  measured=self.compiled([[1,2]]);m=self.formula.metrics(measured,np.asarray([1],dtype=float),atol=0,rtol=0)
  return {'skipped':False,'expr':'end-start','slots':[1,2],'expected':1,'actual':float(measured[0]),'metrics':m,'approved':m['acerto']==1 and m['invalidos']==0}
 def make_plan(self,req):
  goal=req['goal'];steps=[{'id':'validate','kind':'validate','deps':[],'request':{'goal':goal}}] if goal=='validate' else [{'id':'diff','kind':'diff','deps':[],'request':{'from_revision':1,'to_revision':2}},{'id':'generate','kind':'generate','deps':['diff'],'request':{'revision':2,'language':'python'}}]
  key=digest([self.revision,SOURCE,CONTRACT_HASH,req,steps]);chosen=self.meta.choose_recipe(limited=True);sel=chosen['escolhida'];ok=self.meta.validate(sel['passos']);assert ok[0]
  stages=[self.stage('metacognition','choose_recipe+validate',{'selected':sel,'valid':list(ok),'scope':chosen['escopo']})];per={}
  for step in steps:
   facts={'typed':[True],'source':[req['source']==SOURCE],'contract':[req['contract']==CONTRACT_HASH],'local_only':[True],'allowed_goal':[goal in ('validate','compare_generate')],'kind':[step['kind'] in ('validate','diff','generate')]}
   pol=self.policy(facts,'qa_task')
   if not pol['approved']:raise ValueError('rule denied')
   form=self.form(step);assert form.get('skipped') or form.get('approved')
   per[step['id']]=[self.stage('rules','MotorRegras.decidir+valor_fato',pol),self.stage('formulas','skip' if form['skipped'] else 'compile_expr+metrics',form)]
  graph=self.v32.grafo_receita({'nos':[s['id'] for s in steps],'arestas':[[a,s['id']] for s in steps for a in s['deps']]});stages.append(self.stage('recipes','grafo_receita',graph))
  return {'key':key,'revision':self.revision,'stages':stages,'perStep':per,'order':graph['ordem'],'steps':steps}
 def final(self,plan,result,trace):
  conform=self.v31.conformidade({'variantes':[plan['order']],'observado':trace});ok=result['oracle_verified'] is True and conform['conforme'] and plan['revision']==self.revision
  pol=self.policy({'native_verified':[ok],'source_current':[True],'no_external':[True]},'graph_evidence');meta=self.meta.validate(plan['stages'][0]['result']['selected']['passos']);ok=ok and pol['approved'] and meta[0]
  return {'revision':self.revision,'preflightKey':plan['key'],'approved':bool(ok),'resultDigest':digest(result),'stages':[self.stage('recipes','conformidade',conform),self.stage('rules','MotorRegras.decidir',pol),self.stage('metacognition','validate',list(meta))]}
class NativeSession:
 def __init__(self):
  self.s=server.LocalServer(operations=[],enable_contract_editor=True);self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start();self.native_calls=0;self.trace=[]
  for i,f in enumerate((FIX1,FIX2)):
   status,r=self.call('POST','/commit',{'contract_id':'synthetic-catalog','expected_revision':i,'contract':f});assert status==201 and r['record']['sha256']==digest(f)
  self.native_calls=0;self.trace=[]
 def call(self,m,path,body=None):
  assert path in ('/commit','/validate','/diff','/generate','/experience','') or path=='/contracts/synthetic-catalog/versions/2'
  h={'Authorization':'Bearer '+self.s.token}
  if body is not None:h['Content-Type']='application/json'
  c=http.client.HTTPConnection('127.0.0.1',self.s.server_port,timeout=3)
  try:c.request(m,ROOT+path,body=None if body is None else server.encode(body),headers=h);r=c.getresponse();raw=r.read();return r.status,server.decode(raw)
  finally:c.close()
 def operation(self,step,req):
  k=step['kind'];self.native_calls+=1
  if k=='validate':
   status,out=self.call('POST','/validate',{'contract_id':'synthetic-catalog','revision':2,'operation':OP,'input':req['input'],'response':req['response']});expected=oracle_validate(req['input'],req['response'])
   ok=status==200 and out.get('record',{}).get('sha256')==CONTRACT_HASH and out.get('service_called') is False and all(out.get(a) is b for a,b in expected.items());summary={a:out.get(a) for a in expected}
  elif k=='diff':
   status,out=self.call('POST','/diff',{'contract_id':'synthetic-catalog','from_revision':1,'to_revision':2});ok=status==200 and out.get('from',{}).get('sha256')==digest(FIX1) and out.get('to',{}).get('sha256')==CONTRACT_HASH and out.get('added')==[] and out.get('removed')==[] and out.get('changed')==[OP];summary={a:out.get(a) for a in ('added','removed','changed')}
  elif k=='generate':
   status,out=self.call('POST','/generate',{'contract_id':'synthetic-catalog','revision':2,'language':'python'});source=out.get('source','');ok=status==200 and out.get('record',{}).get('sha256')==CONTRACT_HASH and out.get('language')=='python' and out.get('network_execution') is False and type(source) is str and hashlib.sha256(source.encode()).hexdigest()==out.get('client_sha256') and 'def prepare(' in source and 'def accept(' in source
   # no generated client execution; native generator proof is its pinned digest and local-only contract.
   summary={'client_sha256':out.get('client_sha256'),'language':out.get('language'),'network_execution':out.get('network_execution')}
  else:raise ValueError('unknown native operation')
  self.trace.append(k);return {'kind':k,'status':status,'summary':summary,'verified':bool(ok),'native':True}
 def close(self):self.s.shutdown();self.t.join(3);self.s.server_close()
def typed(req):
 if type(req) is not dict or req.get('source')!=SOURCE or req.get('contract')!=CONTRACT_HASH:return False
 if req.get('goal')=='compare_generate':return set(req)=={'goal','source','contract'}
 if req.get('goal')!='validate' or set(req)!={'goal','source','contract','input','response'}:return False
 # synthetic object only; permit invalid schema values for QA oracle, no arbitrary paths/strings.
 def safe(x):
  if type(x) is dict:return len(x)<=4 and all(type(k) is str and k in {'id','quantity','found','name','extra'} and safe(v) for k,v in x.items())
  if type(x) is str:return len(x)<=64 and all(c.isalnum() or c in ' -_' for c in x)
  return type(x) in (int,bool) and (type(x) is bool or -1000<=x<=1000)
 return safe(req['input']) and safe(req['response']) and len(canonical(req))<=1024
class Adapter:
 def __init__(self,dbpath):
  self.db=sqlite3.connect(dbpath);self.db.executescript("""CREATE TABLE IF NOT EXISTS plans(key TEXT PRIMARY KEY,revision TEXT,body TEXT,body_sha TEXT);CREATE TABLE IF NOT EXISTS routes(route TEXT PRIMARY KEY,plan_key TEXT);CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,state TEXT,plan_key TEXT);CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,key TEXT,category TEXT,body TEXT);CREATE TABLE IF NOT EXISTS graph(key TEXT PRIMARY KEY,goal TEXT,x REAL,y REAL,z REAL,weight REAL,proof TEXT);CREATE TABLE IF NOT EXISTS audit(key TEXT PRIMARY KEY,kind TEXT,body TEXT);""")
  self.factory=Factory(self.db);self.db.execute("UPDATE jobs SET state='interrupted' WHERE state='queued'");self.db.commit();self.native=NativeSession();self.hits=0;self.misses=0
 def route_key(self,req):return digest([self.factory.revision,SOURCE,CONTRACT_HASH,req])
 def getplan(self,req,fast=True):
  route=self.route_key(req)
  if fast:
   row=self.db.execute('SELECT p.body,p.key,p.body_sha FROM routes r JOIN plans p ON r.plan_key=p.key WHERE r.route=? AND p.revision=?',(route,self.factory.revision)).fetchone()
   if row:
    p=json.loads(row[0]);assert p['key']==row[1] and p['revision']==self.factory.revision and digest(p)==row[2] and p['key']==digest([self.factory.revision,SOURCE,CONTRACT_HASH,req,p['steps']]);self.hits+=1;return p,True
  self.misses+=1;p=self.factory.make_plan(req);self.db.execute('INSERT OR IGNORE INTO plans VALUES(?,?,?,?)',(p['key'],p['revision'],canonical(p),digest(p)));self.db.execute('INSERT OR IGNORE INTO routes VALUES(?,?)',(route,p['key']));self.db.commit();return p,False
 def run(self,req,partition='train',fast=True):
  if partition not in ('train','holdout') or not typed(req):
   # rejected preflight never reaches native or graph; four-value rule engine explicit.
   p=self.factory.policy({'typed':[False],'local_only':[True]},'qa_task');assert not p['approved'];key=digest(['reject',repr(req),partition]);self.db.execute('INSERT OR IGNORE INTO audit VALUES(?,?,?)',(key,'negative',canonical({'reason':'typed_gate','rule':p})));self.db.commit();return {'ok':False,'reason':'typed_gate','native_calls':0}
  p,hit=self.getplan(req,fast);jid=secrets.token_hex(16);self.db.execute('INSERT INTO jobs VALUES(?,?,?)',(jid,'queued',p['key']));self.db.commit();before=self.native.native_calls;trace=[];results=[]
  for label in p['order']:
   step=next(s for s in p['steps'] if s['id']==label);r=self.native.operation(step,req);results.append(r);trace.append(r['kind'])
  result={'oracle_verified':all(r['verified'] for r in results),'native_results':results}
  final=self.factory.final(p,result,trace);category='holdout' if partition=='holdout' else ('positive' if final['approved'] and (req['goal']!='validate' or results[0]['summary']['valid']) else 'negative')
  receipt={'id':jid,'plan_key':p['key'],'final':final,'category':category,'result':result,'native_calls':self.native.native_calls-before,'trace':trace,'route_hit':hit}
  # Native result freshness proven every call. Unique proof IDs, exact semantic dedupe for graph credit.
  self.db.execute('INSERT INTO receipts VALUES(?,?,?,?)',(jid,p['key'],category,canonical(receipt)));self.db.execute("UPDATE jobs SET state=? WHERE id=?",('verified' if final['approved'] else 'failed',jid))
  if category=='positive' and final['approved']:
   k=digest([p['key'],final['resultDigest']]);x=float(len(p['steps']));y=float(len(req.get('input',{}))) if type(req.get('input')) is dict else 0.;z=float(len(req.get('response',{}))) if type(req.get('response')) is dict else 0.;w=(1+len(trace))/(1+len(p['steps']))
   added=self.db.execute('INSERT OR IGNORE INTO graph VALUES(?,?,?,?,?,?,?)',(k,req['goal'],x,y,z,w,jid)).rowcount
   if added:
    support=self.db.execute('SELECT count(*) FROM graph WHERE goal=? AND x=? AND y=? AND z=?',(req['goal'],x,y,z)).fetchone()[0];self.db.execute('UPDATE graph SET weight=? WHERE goal=? AND x=? AND y=? AND z=?',(float(support),req['goal'],x,y,z));self.factory.meta.assertion(self.db,k,'typed_factory_verified',True,time.time(),None,final['resultDigest'])
  elif category=='negative':
   k=digest([p['key'],final['resultDigest'],'negative']);added=self.db.execute('INSERT OR IGNORE INTO audit VALUES(?,?,?)',(k,'negative',canonical(final))).rowcount
   if added:self.factory.meta.reflect(self.db,'receita','newapi-r461',{'audit':k,'reason':'negative schema result or final mismatch'})
  self.db.commit();return {'ok':final['approved'],'category':category,'receipt':receipt}
 def shortlist(self,goal,x,y,z):
  # semantic 3D weighted suggestions consultive; exact route lookup never depends on ranking.
  rows=self.db.execute('SELECT key,x,y,z,weight FROM graph WHERE goal=?',(goal,)).fetchall()
  return sorted([{'key':k,'score':w/(1+math.sqrt((x-a)**2+(y-b)**2+(z-c)**2))} for k,a,b,c,w in rows],key=lambda r:(-r['score'],r['key']))[:5]
 def status(self):
  return {'factory_revision':self.factory.revision,'source':SOURCE,'contract':CONTRACT_HASH,'hits':self.hits,'misses':self.misses,'plans':self.db.execute('SELECT count(*) FROM plans').fetchone()[0],'receipts':dict(self.db.execute('SELECT category,count(*) FROM receipts GROUP BY category')),'graph_nodes':self.db.execute('SELECT count(*) FROM graph').fetchone()[0],'negative_audit':self.db.execute("SELECT count(*) FROM audit WHERE kind='negative'").fetchone()[0],'neural':'conditional-no-integrated-engine','native_calls':self.native.native_calls,'interrupted':self.db.execute("SELECT count(*) FROM jobs WHERE state='interrupted'").fetchone()[0]}
 def close(self):self.native.close();self.db.close()

