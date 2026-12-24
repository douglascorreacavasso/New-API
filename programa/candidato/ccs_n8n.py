"""Read-only CCS -> New API -> n8n verification corridor.

The caller supplies a trusted existing-container preflight, exact workflow expectation,
and transient n8n key. Neither the key nor workflow graph is put in a job or receipt.
No Docker subprocess, start, credential creation, activation or external request.
"""
from __future__ import annotations
import hashlib, http.client, json, re
from urllib.parse import quote

STATUS = "ccs.n8n.status"
VERIFY = "ccs.n8n.verify_workflow"
PORT = 5679
TYPES = {"telegramApi", "httpQueryAuth", "httpHeaderAuth"}
ID = r"[A-Za-z0-9_-]{1,80}"
HEX = r"[a-f0-9]{64}"
def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def valid_id(value):
    return isinstance(value,str) and re.fullmatch(ID,value) is not None
def valid_hash(value):
    return isinstance(value,str) and re.fullmatch(HEX,value) is not None
def status(preflight):
    try:
        observed=preflight()
    except Exception:
        observed=None
    verified=isinstance(observed,dict) and observed.get("verified") is True and observed.get("address")=="127.0.0.1" and observed.get("port")==PORT and valid_hash(observed.get("container_id")) and valid_hash(observed.get("digest"))
    state=observed.get("state") if verified else None
    if state not in ("created","exited","running"): verified=False;state=None
    healthy=verified and state=="running" and observed.get("health") is True
    value={"schema":"newapi.ccs.n8n.status/1","identity_verified":bool(verified),"engine_available":bool(verified),"state":state,"health":bool(healthy),"destination_digest":observed["digest"] if verified else None,"ready_for_telegram":False}
    return {**value,"receipt_sha256":digest(value)}
def n8n_get(key, kind, ident):
    if kind not in ("workflows","credentials") or not valid_id(ident) or not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_.=-]{8,4096}",key):
        raise ValueError("invalid_readback_scope")
    conn=http.client.HTTPConnection("127.0.0.1",PORT,timeout=8)
    try:
        conn.request("GET","/api/v1/"+kind+"/"+quote(ident,safe=""),headers={"X-N8N-API-KEY":key,"Accept":"application/json"})
        response=conn.getresponse();data=response.read(1000001)
        if response.status!=200 or len(data)>1000000:raise ValueError("readback_unavailable")
        value=json.loads(data)
        if not isinstance(value,dict):raise ValueError("readback_unavailable")
        return value
    except (OSError,http.client.HTTPException,UnicodeError,json.JSONDecodeError):
        raise ValueError("readback_unavailable") from None
    finally:conn.close()
def credential_refs(nodes):
    refs={}
    for n in nodes:
        if not isinstance(n,dict):raise ValueError("invalid_nodes")
        bindings=n.get("credentials",{})
        if not isinstance(bindings,dict):raise ValueError("invalid_credentials")
        for typ, ref in bindings.items():
            if typ not in TYPES or not isinstance(ref,dict) or set(ref)-{"id","name"} or not valid_id(ref.get("id")):
                raise ValueError("invalid_credential_reference")
            if typ in refs and refs[typ]!=ref["id"]:raise ValueError("ambiguous_credential_reference")
            refs[typ]=ref["id"]
    return refs
def verify(preflight,get,workflow_id,expected_graph_sha256,expected_credentials):
    if not valid_id(workflow_id) or not valid_hash(expected_graph_sha256) or not isinstance(expected_credentials,dict) or set(expected_credentials)-TYPES or not all(valid_id(v) for v in expected_credentials.values()):
        raise ValueError("invalid_expected_workflow")
    health=status(preflight)
    receipt={"schema":"newapi.ccs.n8n.readback/1","workflow_id":workflow_id,"status":"abstain","identity_verified":health["identity_verified"],"health":health["health"],"graph_sha256":None,"node_count":None,"edge_count":None,"credential_status":{},"active":None,"draft_verified":False,"ready_for_telegram":False,"reason":"engine_or_health_unavailable"}
    def finish():return {**receipt,"receipt_sha256":digest(receipt)}
    if not health["health"]:return finish()
    try:
        w=get("workflows",workflow_id)
        if w.get("id")!=workflow_id or type(w.get("active")) is not bool or not isinstance(w.get("nodes"),list) or not isinstance(w.get("connections"),dict):
            raise ValueError("invalid_workflow_readback")
        nodes,connections=w["nodes"],w["connections"]
        receipt.update(graph_sha256=digest({"nodes":nodes,"connections":connections}),node_count=len(nodes),edge_count=sum(len(batch) for outputs in connections.values() for streams in outputs.values() for batch in streams if isinstance(batch,list)),active=w["active"])
        if receipt["graph_sha256"]!=expected_graph_sha256:raise ValueError("graph_digest_mismatch")
        if credential_refs(nodes)!=expected_credentials:raise ValueError("credential_mapping_mismatch")
        for typ,ident in sorted(expected_credentials.items()):
            c=get("credentials",ident)
            if c.get("id")!=ident or c.get("type")!=typ:raise ValueError("credential_metadata_mismatch")
            receipt["credential_status"][typ]={"id":ident,"present_and_type_verified":True}
        after=status(preflight)
        if not after["health"] or after["destination_digest"]!=health["destination_digest"]:raise ValueError("destination_changed")
        receipt.update(status="verified",draft_verified=not w["active"],reason="inactive_draft_only" if not w["active"] else "active_graph_only_webhook_not_verified")
    except Exception:
        # Never echo remote error messages, body, graph or credentials.
        receipt.update(status="abstain",draft_verified=False,reason="readback_not_confirmed")
    return finish()

def session(preflight,key,workflow_id,graph_sha256,credential_ids,api=None):
    # Pin all expectations at construction by trusted CCS side. No arbitrary destination or credential in payload.
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_.=-]{8,4096}",key):raise ValueError("invalid_transient_key")
    if not valid_id(workflow_id) or not valid_hash(graph_sha256) or not isinstance(credential_ids,dict) or set(credential_ids)-TYPES or not all(valid_id(v) for v in credential_ids.values()):raise ValueError("invalid_expected_workflow")
    expect=dict(credential_ids)
    if api is None:
        import server as api
    def check(p,ctx):
        if ctx.cancel.is_set():raise ValueError("cancelled")
        return status(preflight)
    def read(p,ctx):
        if ctx.cancel.is_set() or p!={"workflow_id":workflow_id,"expected_graph_sha256":graph_sha256}:raise ValueError("scope_mismatch")
        return verify(preflight,lambda k,i:n8n_get(key,k,i),workflow_id,graph_sha256,expect)
    ops=[api.Operation(STATUS,"Consultar identidade e health do n8n existente",api.object_schema({}),check,False,"CCS pinned local destination only"),api.Operation(VERIFY,"Conferir grafo e referências do n8n",api.object_schema({"workflow_id":{"type":"string","pattern":ID,"maxLength":80},"expected_graph_sha256":{"type":"string","pattern":HEX,"maxLength":64}}),read,False,"CCS exact workflow; n8n GET only")]
    return api.LocalServer(0,operations=ops,scope=[STATUS,VERIFY])

def status_session(preflight,api=None):
    """Authenticated discovery before a workflow or n8n key exists."""
    if api is None:
        import server as api
    def check(p,ctx):
        if ctx.cancel.is_set():raise ValueError("cancelled")
        return status(preflight)
    op=api.Operation(STATUS,"Consultar identidade e health do n8n existente",api.object_schema({}),check,False,"CCS pinned local destination only")
    return api.LocalServer(0,operations=[op],scope=[STATUS])

