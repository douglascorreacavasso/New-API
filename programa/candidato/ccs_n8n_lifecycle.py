"""Project-scoped Docker Desktop/n8n lifecycle for New API (R1 candidate).

Only the trusted application constructs the profile. HTTP inputs cannot select
a command, host, name, image, port, mounts or credentials. No shell, pull,
delete, reset, restart, workflow import or activation. Readbacks are projected.
"""
from __future__ import annotations
import hashlib, http.client, json, os, re, socket, subprocess, threading
from pathlib import Path
from dataclasses import dataclass

PROBE="ccs.n8n.lifecycle.preflight"
APPLY="ccs.n8n.lifecycle.apply"
HOST="npipe:////./pipe/dockerDesktopLinuxEngine"
HEX=re.compile(r"[a-f0-9]{64}")
IMAGE_ID=re.compile(r"sha256:[a-f0-9]{64}")
FMT='[{{json .Id}},{{json .Name}},{{json .Config.Image}},{{json .Image}},{{json .State.Status}},{{json .Mounts}},{{json .HostConfig.PortBindings}},{{json .HostConfig.Privileged}},{{json .HostConfig.NetworkMode}},{{json .HostConfig.PidMode}},{{json .HostConfig.CapAdd}},{{json .HostConfig.Devices}}]'
MAX_OUTPUT=2_000_000
LOCK=threading.Lock()

@dataclass(frozen=True)
class Profile:
    id: str="clima-br-telegram"
    container: str="n8n-pos-clima"
    image: str="n8nio/n8n@sha256:d53243d06c7f7de81910ac922ff55ed4b58c9c3c761d7f2f8443d0567990def3"
    port: int=5679
    data: str="E:/POS_CHATBOT_CLIMA/n8n-data"
    workflow: str="E:/POS_CHATBOT_CLIMA/workflow-chatbot-telegram(2).json"

CLIMA=Profile()
def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

class Blocked(ValueError): pass

def normalized_path(path):
    if not isinstance(path,str): return None
    p=path.replace("\\","/").rstrip("/").lower()
    for prefix in ("/run/desktop/mnt/host/","/host_mnt/","/mnt/host/"):
        if p.startswith(prefix):
            part=p[len(prefix):]
            if len(part)==1 and part.isalpha():p=part+":"
            elif len(part)>2 and part[1]=="/":p=part[0]+":"+part[1:]
    if re.fullmatch(r"[a-z]:",p):return p
    if re.fullmatch(r"[a-z]:/[^\x00]+",p) and all(x not in (".","..","") for x in p[3:].split("/")):return p
    return None

def overlap(a,b):
    if a is None or b is None:return False
    return a==b or a.startswith(b+"/") or b.startswith(a+"/")

def allowed_digests(p):
    s=p.image.split("@sha256:",1)[-1]
    return {prefix+"n8nio/n8n@sha256:"+s for prefix in ("","docker.io/","docker.n8n.io/")}

class DockerDesktop:
    """Windows official Docker CLI, fixed path/engine. No credentials read."""
    def __init__(self,profile):
        self.p=profile
        self.exe=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Docker"/"Docker"/"resources"/"bin"/"docker.exe"
        self.desktop=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Docker"/"Docker"/"Docker Desktop.exe"
    def installed(self):
        return os.name=="nt" and self.exe.is_file() and self.desktop.is_file()
    def _run(self,args,timeout,desktop=False):
        if not self.installed():raise Blocked("docker_desktop_not_detected")
        env=os.environ.copy()
        for k in ("DOCKER_HOST","DOCKER_CONTEXT","DOCKER_TLS_VERIFY","DOCKER_CERT_PATH"):env.pop(k,None)
        argv=[str(self.exe),*(() if desktop else ("--host",HOST)),*args]
        try:r=subprocess.run(argv,capture_output=True,timeout=timeout,shell=False,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),env=env)
        except (OSError,subprocess.TimeoutExpired):raise Blocked("docker_command_unconfirmed") from None
        if r.returncode!=0 or len(r.stdout)>MAX_OUTPUT:raise Blocked("docker_command_unconfirmed")
        try:return r.stdout.decode("utf-8").strip()
        except UnicodeError:raise Blocked("docker_response_invalid") from None
    def desktop_status(self):
        try:
            row=json.loads(self._run(("desktop","status","--format","json"),5,desktop=True))
            status=row.get("Status",row.get("status")) if isinstance(row,dict) else None
            if not isinstance(status,str):return "unknown"
            status=status.lower().strip().replace("-","_").replace(" ","_")
            return status if status in ("running","stopped","starting","stopping","resource_saver","paused") else "unknown"
        except (Blocked,ValueError,TypeError):return "unknown"
    def open_desktop(self):
        self._run(("desktop","start","--detach"),15,desktop=True)
    def engine(self):
        try:return self._run(("info","--format","{{json .OSType}}"),8)=='"linux"'
        except Blocked:return False
    def containers(self):
        rows=self._run(("container","ls","-a","--no-trunc","--format","{{.ID}}"),10).splitlines()
        if len(rows)>128 or any(not HEX.fullmatch(i) for i in rows) or len(rows)!=len(set(rows)):raise Blocked("inventory_invalid")
        return rows
    def inspect(self,ident):
        if not isinstance(ident,str) or not HEX.fullmatch(ident):raise Blocked("invalid_container_id")
        x=json.loads(self._run(("container","inspect","--format",FMT,ident),10))
        if not isinstance(x,list) or len(x)!=12 or x[0]!=ident:raise Blocked("identity_inconsistent")
        return x
    def image_digests(self,ident):
        if not isinstance(ident,str) or not (IMAGE_ID.fullmatch(ident) or ident==self.p.image):raise Blocked("invalid_image")
        x=json.loads(self._run(("image","inspect","--format","{{json .RepoDigests}}",ident),10))
        if not isinstance(x,list):raise Blocked("image_unconfirmed")
        return x
    def paths(self):
        p=self.p
        try:return (Path(p.data).is_dir() and Path(p.workflow).is_file() and
                    normalized_path(str(Path(p.data).resolve(strict=True)))==normalized_path(p.data) and
                    normalized_path(str(Path(p.workflow).resolve(strict=True)))==normalized_path(p.workflow))
        except OSError:return False
    def occupied(self):
        with socket.socket() as s:
            try:
                if os.name=="nt":s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                s.bind(("127.0.0.1",self.p.port));return False
            except OSError:return True
    def health(self):
        conn=http.client.HTTPConnection("127.0.0.1",self.p.port,timeout=2)
        try:conn.request("GET","/healthz");return conn.getresponse().status==200
        except (http.client.HTTPException,OSError):return False
        finally:conn.close()
    def start(self,ident):
        if not isinstance(ident,str) or not HEX.fullmatch(ident):raise Blocked("invalid_container_id")
        self._run(("start",ident),15)
    def create(self):
        # --mount, not -v: must not silently create absent source paths.
        # --pull=never: no registry access; only the verified pinned local image.
        p=self.p
        return self._run(("container","create","--pull=never","--name",p.container,
            "--label","io.ccs.project="+p.id,"--publish",f"127.0.0.1:{p.port}:5678",
            "--mount",f"type=bind,src={p.data},dst=/home/node/.n8n",
            "--mount",f"type=bind,src={p.workflow},dst=/workflow-clima.json,readonly",
            "--env","GENERIC_TIMEZONE=America/Sao_Paulo","--env","TZ=America/Sao_Paulo",
            p.image),15)

def _validated_target(row,p,d):
    ident,name,image,image_id,state,mounts,ports,priv,net,pid,cap,devices=row
    if not HEX.fullmatch(ident) or name!="/"+p.container or not IMAGE_ID.fullmatch(image_id):raise Blocked("identity_mismatch")
    if not any(v in allowed_digests(p) for v in d.image_digests(image_id)):raise Blocked("image_pin_mismatch")
    if state not in ("created","exited","running"):raise Blocked("container_state_unsafe")
    if ports!={"5678/tcp":[{"HostIp":"127.0.0.1","HostPort":str(p.port)}]}:raise Blocked("port_mapping_mismatch")
    if priv is not False or net=="host" or pid=="host" or cap not in ([],None) or devices not in ([],None):raise Blocked("container_policy_mismatch")
    if not isinstance(mounts,list) or len(mounts)!=2:raise Blocked("mounts_mismatch")
    by={m.get("Destination"):m for m in mounts}
    for target,source,rw in (("/home/node/.n8n",p.data,True),("/workflow-clima.json",p.workflow,False)):
        m=by.get(target,{})
        if m.get("Type")!="bind" or m.get("RW") is not rw or normalized_path(m.get("Source"))!=normalized_path(source):raise Blocked("mounts_mismatch")
    return ident,state

def preflight(d,p=CLIMA):
    # Fixed projection only; never propagate CLI stderr, environment or full inspect.
    info={"schema":"newapi.ccs.n8n.lifecycle/1","profile":p.id,"container":p.container,"port":p.port,"address":"127.0.0.1","image":p.image,"data_mount":p.data,"workflow_mount":p.workflow,
          "installed":False,"desktop":"unknown","engine":False,"inventory_confirmed":False,"identity_verified":False,"absent_verified":False,"container_id":None,"state":None,"healthy":False,"next_action":"blocked","reason":"unknown","ready_for_telegram":False}
    def finish():return {**info,"digest":digest(info)}
    try:
        info["installed"]=d.installed() is True
        if not info["installed"]:info["reason"]="install_not_detected";return finish()
        info["desktop"]=d.desktop_status()
        if info["desktop"] not in ("running","stopped","starting","stopping","resource_saver","paused","unknown"):info["desktop"]="unknown"
        info["engine"]=d.engine() is True
        if not info["engine"]:
            if info["desktop"]=="stopped":
                info.update(next_action="open_desktop",reason="desktop_stopped")
            elif info["desktop"] in ("resource_saver","paused"):info["reason"]="resource_saver_or_paused_engine_unconfirmed"
            else:info["reason"]="engine_unavailable_not_absence"
            return finish()
        ids=d.containers()
        if not isinstance(ids,list) or len(ids)>128 or any(not isinstance(i,str) or not HEX.fullmatch(i) for i in ids) or len(set(ids))!=len(ids):raise Blocked("inventory_invalid")
        rows=[d.inspect(i) for i in ids]
        if any(not isinstance(r,list) or len(r)!=12 or r[0]!=i or not isinstance(r[1],str) or not isinstance(r[5],list) or any(not isinstance(m,dict) or not isinstance(m.get("Type"),str) or not isinstance(m.get("Source"),str) for m in r[5]) for r,i in zip(rows,ids)):raise Blocked("inventory_invalid")
        info["inventory_confirmed"]=True
        matches=[r for r in rows if r[1]=="/"+p.container]
        if len(matches)>1:raise Blocked("identity_ambiguous")
        others=[r for r in rows if r[1]!="/"+p.container]
        for r in others:
            if any(isinstance(m,dict) and m.get("Type")=="bind" and any(overlap(normalized_path(m.get("Source")),normalized_path(s)) for s in (p.data,p.workflow)) for m in r[5]):raise Blocked("mount_in_use_by_other")
        if matches:
            ident,state=_validated_target(matches[0],p,d)
            info.update(identity_verified=True,container_id=ident,state=state)
            if state=="running":
                info["healthy"]=d.health() is True
                info.update(next_action="none",reason="healthy" if info["healthy"] else "running_wait_health")
            elif d.paths() is not True:info["reason"]="source_paths_unconfirmed"
            elif d.occupied() is not False:info["reason"]="port_occupied"
            else:info.update(next_action="start_existing",reason="verified_existing")
        else:
            info["absent_verified"]=True
            if d.paths() is not True:info["reason"]="source_paths_unconfirmed"
            elif d.occupied() is not False:info["reason"]="port_occupied"
            elif not any(v in allowed_digests(p) for v in d.image_digests(p.image)):info["reason"]="image_not_verified_locally"
            else:info.update(next_action="create_and_start",reason="confirmed_absent_local_image")
    except (Blocked,ValueError,TypeError,KeyError,IndexError,AttributeError,OSError) as e:
        info.update(next_action="blocked",reason=str(e) if isinstance(e,Blocked) and str(e) in {"docker_desktop_not_detected","docker_command_unconfirmed","docker_response_invalid","inventory_invalid","identity_inconsistent","invalid_container_id","invalid_image","image_unconfirmed","identity_mismatch","image_pin_mismatch","container_state_unsafe","port_mapping_mismatch","container_policy_mismatch","mounts_mismatch","identity_ambiguous","mount_in_use_by_other"} else "state_unconfirmed")
    return finish()

def apply(d,expected,confirmed,action,p=CLIMA,cancel=lambda:False):
    if confirmed is not True or not isinstance(expected,str) or not HEX.fullmatch(expected) or action not in ("open_desktop","start_existing","create_and_start"):raise Blocked("confirmation_required")
    if not LOCK.acquire(False):raise Blocked("operation_in_progress")
    try:
        before=preflight(d,p)
        if before["digest"]!=expected or before["next_action"]!=action:raise Blocked("fresh_preflight_required")
        if cancel():raise Blocked("cancelled")
        changed=[]
        try:
            if action=="open_desktop":d.open_desktop();changed.append("desktop_launch_requested")
            elif action=="start_existing":d.start(before["container_id"]);changed.append("existing_start_requested")
            else:
                if not before["absent_verified"]:raise Blocked("absence_not_verified")
                ident=d.create();changed.append("create_requested")
                if not isinstance(ident,str) or not HEX.fullmatch(ident):raise Blocked("create_receipt_unconfirmed")
                proof=preflight(d,p)
                if not proof["identity_verified"] or proof["container_id"]!=ident or proof["next_action"]!="start_existing":raise Blocked("created_identity_unconfirmed")
                if cancel():return {"before_digest":expected,"effects":changed,"status":"partial_check_required","readback":proof}
                d.start(ident);changed.append("created_start_requested")
            after=preflight(d,p)
            # Do not claim readiness unless live n8n /healthz confirms.
            ok=after["identity_verified"] and after["state"]=="running" and after["healthy"]
            same=action!="start_existing" or after["container_id"]==before["container_id"]
            same=same and (action!="create_and_start" or after["container_id"]==ident)
            return {"before_digest":expected,"effects":changed,"status":"healthy" if ok and same else "check_required","readback":after}
        except Exception:
            # Command errors are ambiguous: do not retry, delete or create again.
            return {"before_digest":expected,"effects":changed,"status":"partial_check_required","readback":preflight(d,p)}
    finally:LOCK.release()

def session(api,driver=None,operation=None):
    d=driver or DockerDesktop(CLIMA)
    def inspect(p,ctx):
        if ctx.cancel.is_set():raise Blocked("cancelled")
        return preflight(d,CLIMA)
    def execute(p,ctx):return apply(d,p["digest"],p["confirmed"],p["action"],CLIMA,ctx.cancel.is_set)
    ops=[api.Operation(PROBE,"Consultar Docker Desktop e identidade n8n local",api.object_schema({}),inspect,False,"profile clima-br-telegram; fixed local engine and projected metadata only"),
         api.Operation(APPLY,"Autorizar ação de ciclo de vida n8n confirmada",api.object_schema({"confirmed":{"type":"boolean","enum":[True]},"digest":{"type":"string","pattern":"[a-f0-9]{64}","maxLength":64},"action":{"type":"string","enum":["open_desktop","start_existing","create_and_start"]}}),execute,True,"profile clima-br-telegram; strict preflight digest; no arbitrary command or secrets")]
    if operation not in (PROBE,APPLY):raise ValueError("scope_mismatch")
    return api.LocalServer(0,operations=[op for op in ops if op.id==operation],scope=[operation])
