"""New API -> RIP photo.build: only approved isolated synthetic visual workspace.
No arbitrary source, commands, project paths, external data, installation or execution
of the resulting EXE. Existing output means stop/reconcile, never rebuild.
"""
from __future__ import annotations
import base64,json,math,os,re,struct,subprocess,threading,time
from pathlib import Path
from server import LocalServer,Operation,object_schema
from rip_cloner_api import Client,check_server,file_pin,canonical,sha,NODE_SHA
from rip_photo_api import PHOTO_SHA,validate_boxes,SCHEMA as SOURCE_SCHEMA

HERE=Path(__file__).resolve().parent
OP="rip.photo.build"
CSC_SHA="aae1db57f898ca8bda18590c56f86ced6d0ead80c22033b76fdfE9119706f116".lower()
SCHEMA=object_schema({**SOURCE_SCHEMA["properties"],"asset_id":{"type":"string","enum":["synthetic-assets-v1"]}})
ASSETS=("asset-screen.png","asset-logo.png")
OUTPUTS={"icone.ico","tela.png","Replica.cs","fluxo.json","LEIA-ME.md","Replica.exe"}

def regular(p):
    return p.is_file() and not p.is_symlink() and not getattr(p.stat(),"st_file_attributes",0)&0x400
def guard_ok(path,now=time.time):
    try:
        p=Path(path)
        if not regular(p) or p.stat().st_size>262144:return False
        s=json.loads(p.read_text(encoding="utf-8"))
        r=s["resources"]
        return (s["schema"]=="bim-motriz-supervisor/1" and s["enabled"] is True and
                type(s["updated"]) in (int,float) and -5<=now()-s["updated"]<=95 and
                all(type(r.get(k)) in (int,float) and math.isfinite(r[k]) for k in ("cpu_pct","ram_gib","e_free_gib")) and
                0<=r["cpu_pct"]<55 and r["ram_gib"]>=6.5 and r["e_free_gib"]>=30)
    except (OSError,ValueError,KeyError,TypeError):return False

def image(p,expected,dims=None):
    if not regular(p) or not 32<=p.stat().st_size<=131072:raise ValueError("only bounded synthetic png")
    b=p.read_bytes()
    if sha(b)!=expected or b[:8]!=b"\x89PNG\r\n\x1a\n" or b[12:16]!=b"IHDR":
        raise PermissionError("asset pin mismatch")
    w,h=struct.unpack(">II",b[16:24])
    if not 1<=w<=4096 or not 1<=h<=4096 or (dims is not None and (w,h)!=dims):raise ValueError("image dimensions")
    return b,(w,h)

class BuildGrant:
    """Explicit local grant; no path or approval ever accepted through HTTP DTO."""
    def __init__(self,workspace,asset_hashes,boxes,guard_status,*,approved=False):
        if approved is not True or set(asset_hashes)!=set(ASSETS) or not all(re.fullmatch("[a-f0-9]{64}",asset_hashes[k]) for k in ASSETS):
            raise PermissionError("exact local build grant required")
        supplied=Path(workspace)
        if not supplied.is_absolute() or supplied.is_symlink() or getattr(supplied.lstat(),"st_file_attributes",0)&0x400:raise PermissionError("invalid workspace binding")
        self.workspace=supplied.resolve(strict=True)
        if self.workspace.is_symlink() or not self.workspace.is_dir() or getattr(self.workspace.stat(),"st_file_attributes",0)&0x400:raise PermissionError("invalid workspace")
        if set(p.name for p in self.workspace.iterdir())!=set(ASSETS):raise PermissionError("isolated new workspace must contain only pinned synthetic assets")
        self.hashes=asset_hashes.copy()
        self.boxes=validate_boxes(boxes);self.boxes_sha=sha(canonical(self.boxes))
        self.guard_status=Path(guard_status).resolve(strict=True)
        self.output=self.workspace/"visual-rip-build"
        self.identity=(self.workspace.stat().st_dev,self.workspace.stat().st_ino)
        self.verify()
    def verify(self):
        if not guard_ok(self.guard_status):raise PermissionError("resources/status guard not satisfied")
        if self.output.exists() or set(p.name for p in self.workspace.iterdir())!=set(ASSETS):raise PermissionError("workspace already used; reconcile, no retry")
        if (self.workspace.stat().st_dev,self.workspace.stat().st_ino)!=self.identity:raise PermissionError("workspace identity changed")
        screen,dims=image(self.workspace/ASSETS[0],self.hashes[ASSETS[0]])
        icon,_=image(self.workspace/ASSETS[1],self.hashes[ASSETS[1]],(256,256))
        if any(b["rect"][0]+b["rect"][2]>dims[0] or b["rect"][1]+b["rect"][3]>dims[1] for b in self.boxes):raise ValueError("box outside synthetic canvas")
        return screen,icon

class NativeBuild:
    def __init__(self,grant,node,module,compiler,runner=HERE/"rip_photo_build_runner.cjs"):
        if not isinstance(grant,BuildGrant):raise PermissionError("no local grant")
        self.grant=grant;self.node=file_pin(node,NODE_SHA);self.module=file_pin(module,PHOTO_SHA)
        self.compiler=file_pin(compiler,CSC_SHA);expected=Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        if self.compiler.resolve()!=expected.resolve():raise PermissionError("unexpected compiler")
        self.runner=Path(runner).resolve(strict=True);self.pins=[(q.stat().st_size,q.stat().st_mtime_ns) for q in (self.node,self.module,self.compiler,self.runner)]
        self.runner_sha=sha(self.runner.read_bytes())
    @classmethod
    def installed(cls,grant):
        app=Path(os.environ["LOCALAPPDATA"])/"Programs";system=Path(os.environ["SystemRoot"])
        return cls(grant,app/"CriaChatStudio/runtime-0.12.21-amd64/node.exe",
                   app/"RIP Studio Alpha10 Piloto/resources/app/src/foto.cjs",system/"Microsoft.NET/Framework64/v4.0.30319/csc.exe")
    def run(self,p,ctx):
        if type(p) is not dict or set(p)!={"request_id","layout_id","lang","boxes","asset_id"} or p["request_id"]!="megavisi-phase1" or p["layout_id"]!="megavisi-ui-v1" or p["lang"]!="CS" or p["asset_id"]!="synthetic-assets-v1":raise PermissionError("scope not granted")
        if sha(canonical(validate_boxes(p["boxes"])))!=self.grant.boxes_sha:raise PermissionError("layout differs from approved grant")
        if ctx.cancel.is_set():raise ValueError("cancelled before effects")
        screen,icon=self.grant.verify()
        if self.pins!=[(q.stat().st_size,q.stat().st_mtime_ns) for q in (self.node,self.module,self.compiler,self.runner)] or sha(self.runner.read_bytes())!=self.runner_sha:raise PermissionError("source changed")
        data={"lang":"CS","boxes":p["boxes"],"img":"data:image/png;base64,"+base64.b64encode(screen).decode(),
              "logo":"data:image/png;base64,"+base64.b64encode(icon).decode()}
        env=dict(os.environ);env["SystemRoot"]=str(self.compiler.parents[3])
        result=subprocess.run([str(self.node),str(self.runner),str(self.module),PHOTO_SHA,str(self.grant.output),env["SystemRoot"]],
            input=canonical(data),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True,shell=False,env=env,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        # If cancellation occurs once native compilation begins, preserve candidate
        # for reconciliation. Do not remove files or retry.
        if ctx.cancel.is_set():raise RuntimeError("cancelled after possible effects; reconcile isolated output")
        if len(result.stdout)>4096:raise ValueError("invalid result size")
        out=json.loads(result.stdout);path=self.grant.output
        if set(p.name for p in path.iterdir())!=OUTPUTS or any(not regular(p) for p in path.iterdir()):raise RuntimeError("unexpected build outputs")
        hashes={n:sha((path/n).read_bytes()) for n in OUTPUTS}
        source=(path/"Replica.cs").read_text(encoding="utf-8-sig")
        if (out.get("compiled") is not True or out.get("visual_only") is not True or sha(source.encode())!=out.get("source_sha256") or
                source.count("MessageBox.Show(")!=len(self.grant.boxes) or hashes["tela.png"]!=self.grant.hashes[ASSETS[0]] or
                json.loads((path/"fluxo.json").read_text(encoding="utf-8"))!=self.grant.boxes):
            raise RuntimeError("artifact proof mismatch")
        exe=path/"Replica.exe"
        if not 1024<=exe.stat().st_size<=5_000_000:raise RuntimeError("exe bounds")
        raw=exe.read_bytes()
        if raw[:2]!=b"MZ" or struct.unpack("<I",raw[60:64])[0]>=len(raw)-4 or raw[struct.unpack("<I",raw[60:64])[0]:][:4]!=b"PE\x00\x00":
            raise RuntimeError("not a PE artifact")
        return {"schema":"newapi.rip-photo-build/1","request_id":p["request_id"],"layout_id":p["layout_id"],
                "visual_only":True,"compiled":True,"executed":False,"general_development_complete":False,
                "written_new_workspace_only":True,"input_sha256":sha(canonical(p)),"source_sha256":out["source_sha256"],
                "compiler_sha256":CSC_SHA,"module_sha256":PHOTO_SHA,"artifact_bytes":len(raw),"artifacts":hashes}
    def operation(self):
        return Operation(OP,"Compilar protótipo visual RIP em workspace local novo e aprovado",SCHEMA,self.run,
                         mutates=True,provenance="RIP Alpha10 foto.build pinned; synthetic assets and workspace grant")

def photo_build(grant,provider=None):
    check_server();provider=provider or NativeBuild.installed(grant)
    if provider.grant is not grant:raise PermissionError("grant differs")
    p={"request_id":"megavisi-phase1","layout_id":"megavisi-ui-v1","lang":"CS","boxes":grant.boxes,"asset_id":"synthetic-assets-v1"}
    with LocalServer(operations=[provider.operation()],scope={OP}) as sv:
        th=threading.Thread(target=sv.serve_forever,daemon=True);th.start()
        try:
            client=Client.__new__(Client)
            st,caps=client.request(sv,"GET","/api/capabilities")
            if st!=200 or [x["id"] for x in caps["operations"]]!=[OP]:raise PermissionError("catalog scope")
            st,contract=client.request(sv,"GET","/openapi.json")
            if st!=200:raise RuntimeError("OpenAPI unavailable")
            st,j=client.request(sv,"POST","/api/jobs",{"operation":OP,"input":p})
            if st!=202 or j.get("operation")!=OP:raise RuntimeError("job not admitted")
            jid=j["id"];deadline=time.monotonic()+45
            if not re.fullmatch("[a-f0-9]{24}",jid):raise ValueError("job id")
            while True:
                st,r=client.request(sv,"GET","/api/jobs/"+jid)
                if st!=200 or r.get("id")!=jid or r.get("operation")!=OP:raise RuntimeError("correlation failure")
                if r["status"]=="completed":break
                if r["status"] not in ("queued","running") or time.monotonic()>=deadline:raise RuntimeError("build not completed; reconcile isolated workspace, no auto retry")
                time.sleep(.2)
            out=r["result"]
            if out["input_sha256"]!=sha(canonical(p)):raise RuntimeError("input not correlated")
            receipt={"schema":"newapi.rip-photo-build-receipt/1","job_id":jid,"operation":OP,"state":"completed",
                     "result_sha256":sha(canonical(out)),"openapi_sha256":sha(canonical(contract)),"visual_only":True,
                     "compiled":True,"executed":False,"general_development_complete":False}
            return {**out,"newapi_receipt":{**receipt,"receipt_id":sha(canonical(receipt))}}
        finally:sv.shutdown();th.join(5)
