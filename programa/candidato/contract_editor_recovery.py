"""Opt-in synthetic contract editing extension; not the missing historical V0.2.
No network, filesystem persistence, subprocess, arbitrary execution, secret storage or service discovery.
"""
from __future__ import annotations
import hashlib, inspect, json, re, threading
from collections import deque
class EditorFault(Exception):
    def __init__(self,status,code,message):
        self.status,self.code,self.message=status,code,message
def fail(status,code,message):raise EditorFault(status,code,message)
ID=re.compile(r'[a-z][a-z0-9_-]{2,39}\Z')
OP=re.compile(r'fixture\.editor\.[a-z][a-z0-9_.-]{1,36}\Z')
PATH=re.compile(r'/fixture/[a-z][a-z0-9_-]{1,40}(?:/[a-z][a-z0-9_-]{1,40}){0,2}\Z')
FIELD=re.compile(r'[A-Za-z][A-Za-z0-9_]{0,31}\Z')
LABEL=re.compile(r'[A-Za-z0-9À-ÿ .,_()/-]{1,100}\Z')
VERSION=re.compile(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}\Z')
MAX_CONTRACTS=8
MAX_VERSIONS=16
MAX_OPS=8
MAX_DOC=12000
METHODS={'get','post','put','patch','delete'}
def exact(x,k):return type(x) is dict and set(x)==set(k)
def label(x):return type(x) is str and LABEL.fullmatch(x) is not None
def positive(x,lo,hi):return type(x) is int and lo<=x<=hi
def doc_error():fail(422,'invalid_contract','Contrato sintético fora do subconjunto fechado.')
def schema_ok(s,level=0):
    if type(s) is not dict or level>5 or type(s.get('type')) is not str:return False
    k=s['type']
    if k=='object':
        if not exact(s,{'type','properties','required','additionalProperties'}) or s['additionalProperties'] is not False:return False
        p,r=s['properties'],s['required']
        return (type(p) is dict and len(p)<=12 and all(type(n) is str and FIELD.fullmatch(n) and schema_ok(v,level+1) for n,v in p.items())
                and type(r) is list and all(type(n) is str for n in r) and len(r)==len(set(r)) and set(r)<=set(p))
    if k=='string':
        return exact(s,{'type','minLength','maxLength'}) and positive(s['minLength'],0,256) and positive(s['maxLength'],s['minLength'],256)
    if k in ('integer','number'):
        return exact(s,{'type','minimum','maximum'}) and type(s['minimum']) is int and type(s['maximum']) is int and -1000000<=s['minimum']<=s['maximum']<=1000000
    if k=='boolean':return exact(s,{'type'})
    if k=='array':
        return exact(s,{'type','items','minItems','maxItems'}) and positive(s['minItems'],0,16) and positive(s['maxItems'],s['minItems'],16) and schema_ok(s['items'],level+1)
    return False
EMPTY={'type':'object','properties':{},'required':[],'additionalProperties':False}
def ops(doc):
    result={}
    for path,methods in doc['paths'].items():
        for method,op in methods.items():
            inp=op['requestBody']['content']['application/json']['schema'] if 'requestBody' in op else EMPTY
            out=op['responses']['200']['content']['application/json']['schema']
            result[op['operationId']]={'method':method.upper(),'path':path,'input':inp,'output':out}
    return result
def validate_doc(doc,encode):
    if not exact(doc,{'openapi','info','servers','paths'}) or doc['openapi']!='3.1.0':doc_error()
    if not exact(doc['info'],{'title','version'}) or not label(doc['info']['title']) or type(doc['info']['version']) is not str or not VERSION.fullmatch(doc['info']['version']):doc_error()
    if doc['servers']!=[{'url':'/'}] or type(doc['paths']) is not dict or not 1<=len(doc['paths'])<=MAX_OPS:doc_error()
    ids=set()
    for path,methods in doc['paths'].items():
        if type(path) is not str or not PATH.fullmatch(path) or type(methods) is not dict or not methods or set(methods)-METHODS:doc_error()
        for method,op in methods.items():
            fields={'operationId','summary','responses'}|({'requestBody'} if method not in ('get','delete') else set())
            if not exact(op,fields) or not label(op['summary']) or type(op['operationId']) is not str or not OP.fullmatch(op['operationId']) or op['operationId'] in ids:doc_error()
            ids.add(op['operationId'])
            if len(ids)>MAX_OPS:doc_error()
            if 'requestBody' in op:
                rb=op['requestBody']
                if not exact(rb,{'required','content'}) or rb['required'] is not True or not exact(rb['content'],{'application/json'}) or not exact(rb['content']['application/json'],{'schema'}) or not schema_ok(rb['content']['application/json']['schema']):doc_error()
            r=op['responses']
            if not exact(r,{'200'}) or not exact(r['200'],{'description','content'}) or not label(r['200']['description']) or not exact(r['200']['content'],{'application/json'}) or not exact(r['200']['content']['application/json'],{'schema'}) or not schema_ok(r['200']['content']['application/json']['schema']):doc_error()
    if len(encode(doc))>MAX_DOC:doc_error()
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode()
def clone(x):return json.loads(canonical(x))
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def fixture():
    return {'openapi':'3.1.0','info':{'title':'Catalogo sintetico local','version':'1.0.0'},'servers':[{'url':'/'}],
            'paths':{'/fixture/catalog':{'post':{'operationId':'fixture.editor.lookup','summary':'Consultar item sintetico',
                'requestBody':{'required':True,'content':{'application/json':{'schema':{'type':'object','properties':{'id':{'type':'integer','minimum':1,'maximum':100}},'required':['id'],'additionalProperties':False}}}},
                'responses':{'200':{'description':'Resposta sintetica','content':{'application/json':{'schema':{'type':'object','properties':{'found':{'type':'boolean'},'name':{'type':'string','minLength':0,'maxLength':32}},'required':['found','name'],'additionalProperties':False}}}}}}}}}
class ContractStore:
    def __init__(self,validator,encoder):
        self.validate,self.encode=validator,encoder
        self.lock=threading.RLock();self.records={};self.events=deque(maxlen=128);self.seq=0
    def _id(self,x):
        if type(x) is not str or not ID.fullmatch(x):fail(422,'invalid_id','ID sintético inválido.')
        return x
    def _event(self,event,ident,record=None,**extra):
        self.seq+=1
        row={'seq':self.seq,'event':event,'contract_id':ident}
        if record:row.update(revision=record['revision'],contract_sha256=record['sha256'])
        row.update(extra);self.events.append(row)
    def _get(self,ident,revision):
        self._id(ident)
        if type(revision) is not int or revision<1 or ident not in self.records or revision>len(self.records[ident]):fail(404,'revision_not_found','Revisão não encontrada.')
        return self.records[ident][revision-1]
    def _meta(self,r):return {k:r[k] for k in ('revision','sha256','semantic_version')}
    def commit(self,data):
        if not exact(data,{'contract_id','expected_revision','contract'}):fail(422,'invalid_commit','Informe ID, revisão esperada e contrato.')
        ident=self._id(data['contract_id']);expected=data['expected_revision'];doc=data['contract']
        if type(expected) is not int or expected<0:fail(422,'invalid_revision','Revisão esperada inválida.')
        validate_doc(doc,self.encode)
        with self.lock:
            rows=self.records.get(ident,[])
            if expected!=len(rows):fail(409,'revision_conflict','Revisão concorrente: recarregue antes de salvar.')
            sha=digest(doc)
            if rows and rows[-1]['sha256']==sha:
                self._event('no_change',ident,rows[-1]);return 200,{'record':self._meta(rows[-1]),'unchanged':True}
            if (not rows and len(self.records)>=MAX_CONTRACTS) or len(rows)>=MAX_VERSIONS:fail(429,'version_limit','Limite local de contratos ou versões.')
            if rows and any(x['semantic_version']==doc['info']['version'] for x in rows):fail(409,'semantic_version_conflict','Versão semântica já utilizada.')
            rec={'revision':len(rows)+1,'sha256':sha,'semantic_version':doc['info']['version'],'contract':clone(doc)}
            self.records.setdefault(ident,[]).append(rec);self._event('committed',ident,rec)
            return 201,{'record':self._meta(rec),'unchanged':False}
    def diff(self,data):
        if not exact(data,{'contract_id','from_revision','to_revision'}):fail(422,'invalid_diff','Informe as duas revisões.')
        ident=data['contract_id']
        with self.lock:
            a=self._get(ident,data['from_revision']);b=self._get(ident,data['to_revision'])
            A,B=ops(a['contract']),ops(b['contract'])
            added=sorted(set(B)-set(A));removed=sorted(set(A)-set(B));changed=sorted(k for k in set(A)&set(B) if A[k]!=B[k])
            self._event('diffed',ident,b)
            return {'from':self._meta(a),'to':self._meta(b),'added':added,'removed':removed,'changed':changed}
    def generate(self,data):
        if not exact(data,{'contract_id','revision','language'}) or data['language']!='python':fail(422,'invalid_generate','Somente cliente Python local sintético.')
        ident=data['contract_id']
        with self.lock:
            r=self._get(ident,data['revision']);mapping=ops(r['contract'])
            # Exact validated native base function; document is encoded as a JSON string literal.
            source='# Generated from immutable synthetic OpenAPI contract; no network transport.\nimport json, math, re\n'
            source+='CONTRACT_SHA256 = '+repr(r['sha256'])+'\nOPERATIONS = json.loads('+repr(canonical(mapping).decode())+')\n'
            source+=inspect.getsource(self.validate)+'\n'
            source+= """def prepare(operation,payload):
    if operation not in OPERATIONS: raise ValueError('unknown operation')
    op=OPERATIONS[operation]
    if not validate(payload,op['input']): raise ValueError('invalid input')
    return {'method':op['method'],'path':op['path'],'body':payload}
def accept(operation,response):
    return operation in OPERATIONS and validate(response,OPERATIONS[operation]['output'])
def invoke(operation,payload,transport):
    request=prepare(operation,payload)
    result=transport(request)
    if not accept(operation,result):raise ValueError('invalid response')
    return result
"""
            sh=hashlib.sha256(source.encode()).hexdigest()
            self._event('generated',ident,r,language='python',client_sha256=sh)
            return {'record':self._meta(r),'language':'python','client_sha256':sh,'source':source,'network_execution':False}
    def validate_case(self,data):
        if not exact(data,{'contract_id','revision','operation','input','response'}):fail(422,'invalid_case','Informe operação e exemplo sintético.')
        ident=data['contract_id']
        with self.lock:
            r=self._get(ident,data['revision']);mapping=ops(r['contract']);op=data['operation']
            if type(op) is not str or op not in mapping:fail(404,'unknown_operation','Operação não cadastrada na revisão.')
            iv=self.validate(data['input'],mapping[op]['input']);ov=self.validate(data['response'],mapping[op]['output'])
            self._event('validated',ident,r,input_valid=iv,response_valid=ov)
            return {'record':self._meta(r),'input_valid':iv,'response_valid':ov,'valid':iv and ov,'service_called':False}
    def dispatch(self,method,path,data):
        if method=='GET' and path=='/api/contracts-editor':
            with self.lock:return 200,{'contracts':[{'contract_id':k,'versions':[self._meta(r) for r in v]} for k,v in self.records.items()],'persistence':'session-memory','fixture':fixture()}
        if method=='GET' and path=='/api/contracts-editor/experience':
            with self.lock:return 200,{'events':clone(list(self.events)),'content_logged':False,'service_called':False}
        m=re.fullmatch(r'/api/contracts-editor/contracts/([a-z][a-z0-9_-]{2,39})/versions/([1-9][0-9]{0,2})',path)
        if method=='GET' and m:
            with self.lock:return 200,clone(self._get(m[1],int(m[2])))
        if method=='POST':
            route=path.removeprefix('/api/contracts-editor/')
            if route=='commit':return self.commit(data)
            if route=='diff':return 200,self.diff(data)
            if route=='generate':return 200,self.generate(data)
            if route=='validate':return 200,self.validate_case(data)
        fail(404,'not_found','Rota de editor não disponível.')
