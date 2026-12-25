"""New API isolated Node-RED R4 GET export; no external calls or credentials."""
import hashlib,json,re
OP='ccs.nodered.prepare_get_draft'
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def receipt(pid,rev,profile,source_digest,flow):
    if set(profile)!={'alias','project_id','source'} or not re.fullmatch('[a-zA-Z0-9_-]{1,60}',profile['alias']) or profile['project_id']!=pid:raise ValueError('Perfil divergente.')
    if not isinstance(flow,list) or not 10<=len(flow)<=50 or flow[0].get('type')!='tab' or flow[0].get('disabled') is not True or sum(n.get('type')=='tab' for n in flow)!=1:raise ValueError('Aba desativada não confirmada.')
    ids={n['id'] for n in flow};types={'tab','http in','http response','function','switch','http request','catch'}
    if len(ids)!=len(flow) or any(n.get('type') not in types or not re.fullmatch('[0-9a-f]{16}',n['id']) or any(k in n for k in ('credentials','credential','password')) or (n['type']!='tab' and n.get('z')!=flow[0]['id']) or any(w not in ids for row in n.get('wires',[]) for w in row) for n in flow):raise ValueError('Grafo fora do subset.')
    http=[n for n in flow if n['type']=='http request'];catch=[n for n in flow if n['type']=='catch']
    if len(http)!=1 or http[0]['method']!='GET' or http[0]['url']!='' or http[0]['ret']!='txt' or http[0]['senderr'] is not True or http[0]['headers']!=[] or len(catch)!=1 or catch[0]['scope']!=[http[0]['id']]:raise ValueError('GET controlado não confirmado.')
    if not re.fullmatch('[0-9a-f]{64}',source_digest):raise ValueError('Digest inválido.')
    out={'target':'node-red-get','project_id':pid,'revision':rev,'api_alias':profile['alias'],'profile_digest':digest(profile),'source_digest':source_digest,'flow_digest':digest(flow),'disabled':True,'deployment':'not_sent','ready_for_telegram':False}
    return {**out,'selection_digest':digest(out)}
def session(api,pid,rev,profile,builder):
    schema=api.object_schema({'project_id':{'type':'string','pattern':'[a-zA-Z0-9_-]+','maxLength':60},'revision':{'type':'integer','minimum':1},'api_alias':{'type':'string','pattern':'[a-zA-Z0-9_-]+','maxLength':60},'expected_digest':{'type':'string','pattern':'([0-9a-f]{64}|)','maxLength':64},'confirmed':{'type':'boolean'}})
    def run(payload,ctx):
        if ctx.cancel.is_set() or [payload['project_id'],payload['revision'],payload['api_alias']]!=[pid,rev,profile['alias']]:raise ValueError('Projeto, revisão ou alias divergente.')
        source,flow=builder();r=receipt(pid,rev,profile,source,flow)
        if payload['confirmed'] is False and payload['expected_digest']=='':return {**r,'new_api_status':'completed','operation':OP}
        if payload['confirmed'] is not True or payload['expected_digest']!=r['selection_digest']:raise ValueError('Digest ou confirmação divergente.')
        return {**r,'flow':flow,'new_api_status':'completed','operation':OP}
    op=api.Operation(OP,'Preparar GET controlado Node-RED inativo',schema,run,False,'Offline, perfil por projeto e sem credenciais')
    return api.LocalServer(0,operations=[op],scope=[OP])
