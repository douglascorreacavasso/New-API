"""CCS -> n8n runtime-neutral candidate. No installation, credentials, or service creation.
Profiles and draft are selected by the trusted local host, not by job input.
"""
from __future__ import annotations
import hashlib,json,os,re,socket,ssl,subprocess,threading,urllib.request,urllib.error,urllib.parse
from dataclasses import dataclass
from pathlib import Path

ID=re.compile(r"[A-Za-z0-9_-]{1,120}\Z")
HEX=re.compile(r"[a-f0-9]{64}\Z")
LOCK=threading.RLock()
MAX=2_000_000
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def graph(x):return {k:x[k] for k in ("nodes","connections","settings")}
def fail():raise ValueError("Contrato/identidade do destino não confirmados.")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
@dataclass(frozen=True)
class Profile:
    id:str
    runtime:str
    base:str
    anchor_id:str
    anchor_sha:str
    container_id:str=""
    image_id:str=""
    mount_source:str=""
    podman_exe:str=""
    podman_sha:str=""
    def __post_init__(self):
        u=urllib.parse.urlsplit(self.base)
        if not ID.fullmatch(self.id) or not ID.fullmatch(self.anchor_id) or not HEX.fullmatch(self.anchor_sha):fail()
        if self.runtime not in ("docker","podman","npm","remote"):fail()
        if u.username or u.password or u.query or u.fragment or not u.hostname or u.path.rstrip("/")!=u.path or "%" in u.path or "\\" in self.base or any(i in (".","..") for i in u.path.split("/")):fail()
        if self.runtime=="remote":
            if u.scheme!="https":fail()
        elif u.scheme!="http" or u.hostname!="127.0.0.1" or not u.port or u.path:fail()
        if self.runtime=="podman":
            if not all(HEX.fullmatch(s) for s in (self.container_id,self.image_id,self.podman_sha)) or not Path(self.mount_source).is_absolute() or not Path(self.podman_exe).is_absolute():fail()
class Transport:
    def __init__(self,p,key):
        self.p=p;self.key=key
        if not isinstance(key,str) or not 1<=len(key)<=4096 or any(ord(c)<33 or ord(c)>126 for c in key):fail()
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    def port_free(self):
        if self.p.runtime=="remote":return False
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1",urllib.parse.urlsplit(self.p.base).port))
                return True
        except OSError:return False
    def get(self,path,authenticated=False):
        if path not in ("/healthz","/healthz/readiness") and not re.fullmatch(r"/api/v1/workflows/[A-Za-z0-9_-]{1,120}",path):fail()
        headers={"Accept":"application/json"}
        if authenticated:headers["X-N8N-API-KEY"]=self.key
        req=urllib.request.Request(self.p.base+path,headers=headers,method="GET")
        try:
            with self.opener.open(req,timeout=4) as r:
                if r.status!=200:return "http_error",None
                if not authenticated:return "ok",None
                raw=r.read(MAX+1)
                if len(raw)>MAX:return "invalid",None
                return "ok",json.loads(raw)
        except urllib.error.HTTPError as e:
            return ("unauthorized" if e.code in (401,403) else "http_error"),None
        except (OSError,ValueError):return "unreachable",None
class Podman:
    def __init__(self,p,run=None):self.p=p;self.run=run or self._run
    def _run(self,args):
        exe=Path(self.p.podman_exe)
        if not exe.is_file() or hashlib.sha256(exe.read_bytes()).hexdigest()!=self.p.podman_sha:fail()
        if os.name!="posix" or not hasattr(os,"geteuid") or os.geteuid()==0:fail()
        env={k:v for k,v in os.environ.items() if k not in ("CONTAINER_HOST","CONTAINER_CONNECTION","CONTAINER_SSHKEY","DOCKER_HOST")}
        r=subprocess.run([str(exe),"--remote=false",*args],env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=20,check=False)
        if r.returncode or len(r.stdout)>MAX:fail()
        return r.stdout
    def inspect(self):
        try:
            info=json.loads(self.run(["info","--format","json"]))
            if info["host"]["security"]["rootless"] is not True or info["host"]["serviceIsRemote"] is not False:return "identity_unknown"
            objects=json.loads(self.run(["container","inspect",self.p.container_id]))
            if len(objects)!=1:fail()
            c=objects[0];port=str(urllib.parse.urlsplit(self.p.base).port)
            mounts=[m for m in c["Mounts"] if m.get("Destination")=="/home/node/.n8n"]
            bindings=c["HostConfig"]["PortBindings"]
            if c["Id"]!=self.p.container_id or c["Image"].removeprefix("sha256:")!=self.p.image_id or c.get("Pod") or c["HostConfig"].get("Privileged") is not False or len(c["Mounts"])!=1 or len(mounts)!=1 or mounts[0].get("Type")!="bind" or mounts[0].get("Source")!=self.p.mount_source or mounts[0].get("RW") is not True or bindings!={"5678/tcp":[{"HostIp":"127.0.0.1","HostPort":port}]}:return "identity_mismatch"
            state=c["State"]["Status"]
            if state=="running" and c["State"].get("Running") is True:return "running"
            if state in ("created","configured","exited","stopped") and c["State"].get("Running") is False:return "stopped"
            return "state_unknown"
        except (OSError,ValueError,KeyError,IndexError,AttributeError,TypeError,subprocess.SubprocessError):return "identity_unknown"
    def start(self):
        # Revalidate immediately, only the exact immutable ID. No create/run/pull/remove.
        state=self.inspect()
        if state=="running":return "already_running"
        if state!="stopped":fail()
        self.run(["container","start",self.p.container_id])
        return "start_requested"
def preflight(p,transport,podman=None):
    health,_=transport.get("/healthz")
    ready="not_checked";identity="not_checked"
    if health=="ok":
        ready,_=transport.get("/healthz/readiness")
        if ready=="ok":
            s,current=transport.get("/api/v1/workflows/"+p.anchor_id,True)
            identity=s
            if s=="ok":
                try:identity="verified" if current["id"]==p.anchor_id and digest(graph(current))==p.anchor_sha else "mismatch"
                except (KeyError,TypeError,ValueError):identity="invalid"
    runtime_state=podman.inspect() if p.runtime=="podman" and podman else "external_lifecycle"
    action="none"
    if p.runtime=="podman" and runtime_state=="stopped" and health=="unreachable" and transport.port_free():action="start_existing"
    online=health==ready=="ok" and identity=="verified"
    if p.runtime=="podman":online=online and runtime_state=="running"
    result={"profile":p.id,"runtime":p.runtime,"health":health,"readiness":ready,"identity":identity,"runtime_state":runtime_state,"action":action,"connection_verified":online,"ready_for_telegram":False}
    return {**result,"digest":digest(result)}
def apply_start(p,transport,podman,confirmation,expected):
    with LOCK:
        now=preflight(p,transport,podman)
        if confirmation is not True or not HEX.fullmatch(expected) or now["digest"]!=expected:fail()
        if now["connection_verified"] is True and now["runtime_state"]=="running":return {"state":"already_running","readback":now}
        if p.runtime!="podman" or now["action"]!="start_existing":fail()
        try:state=podman.start()
        except (ValueError,OSError,subprocess.SubprocessError):state="unconfirmed_do_not_retry_blindly"
        return {"state":state,"readback":preflight(p,transport,podman)}
def draft_bundle(p,transport,workflow,project_id,revision,expected_digest,confirmed,podman=None):
    """Offline export package only: no POST or workflow creation. Existing CCS importer is separate."""
    with LOCK:
        proof=preflight(p,transport,podman)
        if confirmation_invalid(confirmed,expected_digest,proof) or not ID.fullmatch(project_id) or type(revision) is not int or revision<1:fail()
        if not isinstance(workflow,dict) or not {"name","nodes","connections","settings","active"}.issubset(workflow) or set(workflow)-{"name","nodes","connections","settings","active","pinData","tags"} or workflow.get("pinData",{})!={} or workflow.get("tags",[])!=[] or workflow["active"] is not False or not isinstance(workflow["name"],str) or not isinstance(workflow["nodes"],list) or not workflow["nodes"] or not isinstance(workflow["connections"],dict) or not isinstance(workflow["settings"],dict):fail()
        def inspect(v):
            if isinstance(v,dict):
                for k,x in v.items():
                    if not isinstance(k,str) or re.search(r"credential|secret|password|apikey|api_key|authorization|token",k,re.I):fail()
                    inspect(x)
            elif isinstance(v,list):
                for x in v:inspect(x)
        inspect(workflow)
        raw=canonical(workflow)
        if len(raw)>MAX:fail()
        return {"profile":p.id,"project_id":project_id,"revision":revision,"workflow":json.loads(raw),"workflow_sha256":hashlib.sha256(raw).hexdigest(),"graph_sha256":digest(graph(workflow)),"deployment":"not_sent","connection":proof,"ready_for_telegram":False}
def confirmation_invalid(confirmed,expected,proof):
    return confirmed is not True or not isinstance(expected,str) or proof["digest"]!=expected or not proof["connection_verified"]
PROBE="ccs.n8n.target.probe"
START="ccs.n8n.target.start_existing"
EXPORT="ccs.n8n.target.prepare_export"
def session(api,p,key,workflow,project_id,revision,operation,transport=None,podman=None):
    """One-operation New API server; profile/key/draft closure only."""
    transport=transport or Transport(p,key)
    if p.runtime=="podman":podman=podman or Podman(p)
    if operation==PROBE:
        schema=api.object_schema({})
        fn=lambda body,ctx:preflight(p,transport,podman)
    elif operation in (START,EXPORT):
        schema=api.object_schema({"expected_digest":{"type":"string","pattern":"[a-f0-9]{64}","maxLength":64},"confirmed":{"type":"boolean"}})
        fn=(lambda body,ctx:apply_start(p,transport,podman,body["confirmed"],body["expected_digest"])) if operation==START else (lambda body,ctx:draft_bundle(p,transport,workflow,project_id,revision,body["expected_digest"],body["confirmed"],podman))
    else:fail()
    def run(payload,ctx):
        if ctx.cancel.is_set():fail()
        return fn(payload,ctx)
    op=api.Operation(operation,"Destino n8n explicitamente escolhido",schema,run,operation==START,"Sem criação de serviço ou publicação; chave no contexto local")
    return api.LocalServer(0,operations=[op],scope=[operation])
