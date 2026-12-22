"""Offline contract evidence graph. Rankings never call a handler."""
from hashlib import sha256
from collections import defaultdict
import re
import random

def token(x):
    return isinstance(x,str) and re.fullmatch(r'[a-z][a-z0-9-]{0,39}',x) is not None

class EvidenceGraph:
    def __init__(self, verify=lambda _:False):
        self._verify=verify
        self._edges=[]
        self._seen=set()
        self._proofs=set()

    def record(self,event):
        keys={'id','receipt','contract','condition','candidate','family','success'}
        if not isinstance(event,dict) or set(event)!=keys:return False
        if not all(token(event[k]) for k in ('contract','condition','candidate','family')):return False
        if not all(isinstance(event[k],str) and re.fullmatch('[a-f0-9]{64}',event[k]) for k in ('id','receipt')):return False
        if type(event['success']) is not bool:return False
        event=event.copy()
        if len(self._seen)>=2048 or event['id'] in self._seen or event['receipt'] in self._proofs:return False
        try:
            if self._verify(event.copy()) is not True:return False
        except Exception:return False
        self._edges.append(event);self._seen.add(event['id']);self._proofs.add(event['receipt'])
        return True

    def rollback(self, revision):
        if type(revision) is not int or not 0<=revision<=len(self._edges):return False
        del self._edges[revision:]
        return True

    def snapshot(self):
        return {'revision':len(self._edges),'accepted':len(self._seen),'edges':[e.copy() for e in self._edges]}

    def scores(self,contract,condition,candidates):
        out={}
        for c in candidates:
            related=[e for e in self._edges if e['contract']==contract and e['candidate']==c]
            # Strong non-contextual beta-smoothed historical baseline.
            baseline=(1+sum(e['success'] for e in related))/(2+len(related))
            families=defaultdict(list)
            for e in related:
                if e['condition']==condition:families[e['family']].append(e['success'])
            m=len(families)
            local=(1+sum(sum(xs)/len(xs) for xs in families.values()))/(2+m)
            weight=min(.8,m/(m+3))
            out[c]={'score':baseline*(1-weight)+local*weight,'baseline':baseline,'families':m,'weight':weight}
        return out

    def recommend(self,contract,condition,candidates):
        if not token(contract) or not token(condition) or not isinstance(candidates,list) or not 2<=len(candidates)<=8 or not all(token(c) for c in candidates) or len(set(candidates))!=len(candidates):
            return {'status':'abstain','reason':'invalid-query','action':None}
        scores=self.scores(contract,condition,candidates)
        order=sorted(scores,key=lambda c:(-scores[c]['score'],c))
        if min(v['families'] for v in scores.values())<3 or scores[order[0]]['score']-scores[order[1]]['score']<.08:
            return {'status':'abstain','reason':'insufficient-support-or-margin','scores':scores,'action':None}
        return {'status':'shadow','candidate':order[0],'scores':scores,'action':None}

def benchmark():
    rng=random.Random(91531)
    options=['strict','compat']
    graph=EvidenceGraph()
    trusted=[]
    for group in range(12):
        for k in ('canonical','legacy'):
            for c in options:
                for trial in range(8 if k=='canonical' else 4):
                    data=f'{group}-{k}-{c}-{trial}'
                    h=lambda text:sha256(text.encode()).hexdigest()
                    good=(c=='strict')==(k=='canonical')
                    trusted.append(dict(id=h('event-'+data),receipt=h('proof-'+data),contract='format',condition=k,candidate=c,family=f'train-{group}',success=rng.random()<(.88 if good else .21)))
    oracle={e['receipt']:e for e in trusted}
    graph=EvidenceGraph(lambda e:oracle.get(e['receipt'])==e)
    for e in trusted:graph.record(e)
    def holdout(conditions,drift=False):
        wins={'adaptive':0,'pooled':0,'expert':0}; trials=0
        for group in range(8):
            for k in conditions:
                expected='strict' if (k=='canonical')!=drift else 'compat'
                outcomes={c:[rng.random()<(.88 if c==expected else .21) for _ in range(20)] for c in options}
                ranked=graph.recommend('format',k,options)
                pooled=max(options,key=lambda c:ranked['scores'][c]['baseline'])
                expert=expected if not drift else ('strict' if k=='canonical' else 'compat')
                for name,c in (('adaptive',ranked.get('candidate',pooled)),('pooled',pooled),('expert',expert)):wins[name]+=sum(outcomes[c])
                trials+=20
        return {'attempts_per_method':trials,'successes':wins}
    return {'scope':'synthetic-only','train_families':12,'heldout_families':8,
            'standard':holdout(('canonical','legacy')),'drift':holdout(('canonical','legacy'),True),
            'unknown':graph.recommend('format','unknown',options)['status'],
            'mode':'shadow-only','action':None}

def operations():
    def run(payload,ctx):
        if payload!={}:raise ValueError('closed demo payload')
        return benchmark()
    return [dict(id='learning.contracts.demo',summary='Offline synthetic contract ranking',schema={'type':'object','properties':{},'additionalProperties':False},run=run,provenance='NEW-API local statistical evidence graph; no external weights')]
