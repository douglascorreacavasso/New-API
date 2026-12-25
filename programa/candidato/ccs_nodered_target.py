"""New API native operation: one isolated offline Node-RED draft at a time."""
import hashlib,json,re
OP='ccs.nodered.prepare_draft'
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def receipt(pid,rev,source,flow):
    if not isinstance(flow,list) or not 7<=len(flow)<=24 or flow[0].get('type')!='tab' or flow[0].get('disabled') is not True or sum(n.get('type')=='tab' for n in flow)!=1:raise ValueError('Aba importável desativada não confirmada.')
    ids={n['id'] for n in flow}; allowed={'tab','http in','http response','function','switch'}
    if len(ids)!=len(flow) or any(n.get('type') not in allowed or not re.fullmatch('[0-9a-f]{16}',n['id']) or any(k in n for k in ('credentials','credential','password')) or (n['type']!='tab' and n.get('z')!=flow[0]['id']) or any(w not in ids for row in n.get('wires',[]) for w in row) for n in flow):raise ValueError('Grafo fora do subset autorizado.')
    if not re.fullmatch('[0-9a-f]{64}',source):raise ValueError('Digest fonte inválido.')
    meta={'target':'node-red','project_id':pid,'revision':rev,'source_digest':source,'flow_digest':digest(flow),'deployment':'not_sent','disabled':True,'ready_for_telegram':False}
    return {**meta,'selection_digest':digest(meta)}
def session(api,pid,rev,builder):
    schema=api.object_schema({'project_id':{'type':'string','pattern':'[a-zA-Z0-9_-]+','maxLength':60},'revision':{'type':'integer','minimum':1},'expected_digest':{'type':'string','pattern':'([0-9a-f]{64}|)','maxLength':64},'confirmed':{'type':'boolean'}})
    def run(payload,ctx):
        if ctx.cancel.is_set() or payload['project_id']!=pid or payload['revision']!=rev:raise ValueError('Projeto ou revisão divergente.')
        source,flow=builder()
        r=receipt(pid,rev,source,flow)
        if payload['confirmed'] is False and payload['expected_digest']=='':return {**r,'new_api_status':'completed','operation':OP}
        if payload['confirmed'] is not True or payload['expected_digest']!=r['selection_digest']:raise ValueError('Confirmação ou digest inválido.')
        return {**r,'flow':flow,'new_api_status':'completed','operation':OP}
    op=api.Operation(OP,'Preparar pacote Node-RED inativo',schema,run,False,'Offline; nenhum destino remoto, credencial ou deploy')
    return api.LocalServer(0,operations=[op],scope=[OP])
