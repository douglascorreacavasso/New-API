"""New API Forja Digital: exact RIP Alpha10 cloner metadata capability.

Uses existing restricted LocalServer, not Electron renderer IPC. Does not open
source files, execute them, compile, install, delete, or deliver a new app.
"""
from __future__ import annotations
import hashlib,http.client,json,math,os,re,subprocess,threading,time,unicodedata
from pathlib import Path,PurePosixPath
from server import LocalServer,Operation,object_schema

HERE=Path(__file__).resolve().parent
OP="rip.cloner.report"
NODE_SHA="247e9693d316da9857e44990e5e11709f596f18112251b8026ec6eed80bdf38a"
RIP_SHA="8bcf0f74bec80087bb46e96e84a376e375612cddfac54d6988e4af3031643605"
SERVER_BLOB="ba45c9cf06da484a3917868fe9a41106e1dfb71f"
MAX_FILES=64;MAX_SIZE=10**12;MAX_BODY=16384
NAME=re.compile(r"[\w .()[\]-]{1,80}\Z",re.UNICODE)
DEVICE_NAME=re.compile(r"(?:con|prn|aux|nul|com[0-9]|lpt[0-9])\Z",re.I)
PROTECTED=re.compile(r"nerael|arch[ _-]*neural|cerebro|credentials?|credenciais?|secrets?|senhas?|passwords?|tokens?|private[ _-]*keys?|conversas?|sessions?|cookies?|[.]git|[.]ssh|[.]env|armas?|weapon|missil|missile|drone.*(?:ataque|attack)",re.I)

def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def file_pin(path,expected):
    p=Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file() or getattr(p.stat(),"st_file_attributes",0)&0x400:
        raise PermissionError("unverified native source")
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    if h.hexdigest()!=expected:raise PermissionError("native source pin mismatch")
    return p
def check_server():
    p=HERE/"server.py";raw=p.read_bytes()
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()!=SERVER_BLOB:
        raise PermissionError("New API runtime source differs")
def metadata(files):
    if type(files) is not list or not 1<=len(files)<=MAX_FILES:
        raise ValueError("bounded metadata list required")
    out=[];seen=set();total=0
    for x in files:
        if type(x) is not dict or set(x)!={"path","size"}:
            raise ValueError("closed metadata dto")
        path=x["path"];size=x["size"]
        if not isinstance(path,str) or not 0<len(path)<=160 or "\\" in path or ":" in path or path.startswith("/") or PROTECTED.search(path):
            raise PermissionError("protected or absolute path")
        parts=path.split("/")
        # RIP target is Windows; case/compatibility aliases must not create
        # distinct metadata rows for an ambiguous or reserved Windows name.
        canonical_parts=[unicodedata.normalize("NFKC",c) for c in parts]
        canonical_path="/".join(canonical_parts)
        if PROTECTED.search(canonical_path):
            raise PermissionError("protected normalized name")
        if any(not NAME.fullmatch(c) or not NAME.fullmatch(n) or c in (".","..") or
               n in (".","..") or c.strip()!=c or n.strip()!=n or c.endswith(".") or n.endswith(".") or
               DEVICE_NAME.fullmatch(n.split(".",1)[0].rstrip())
               for c,n in zip(parts,canonical_parts)):
            raise ValueError("ambiguous or reserved Windows metadata name")
        key=canonical_path.casefold()
        if key in seen:raise ValueError("duplicate metadata path")
        if type(size) is not int or not 0<=size<=MAX_SIZE:raise ValueError("invalid size")
        seen.add(key);total+=size
        if total>MAX_SIZE:raise ValueError("total bytes outside bound")
        out.append({"path":path,"size":size})
    if len(canonical({"operation":OP,"input":{"request_id":"megavisi-phase1","files":out}}))>MAX_BODY:
        raise ValueError("request does not fit New API envelope")
    return out

SCHEMA=object_schema({"request_id":{"type":"string","enum":["megavisi-phase1"]},
 "files":{"type":"array","minItems":1,"maxItems":MAX_FILES,"items":object_schema({
 "path":{"type":"string","minLength":1,"maxLength":160},
 "size":{"type":"integer","minimum":0,"maximum":MAX_SIZE}})}})

class NativeReport:
    def __init__(self,node,module,runner=HERE/"rip_cloner_runner.cjs"):
        self.node=file_pin(node,NODE_SHA);self.module=file_pin(module,RIP_SHA);self.runner=Path(runner).resolve(strict=True)
        self.stats=[(p.stat().st_size,p.stat().st_mtime_ns) for p in (self.node,self.module,self.runner)]
        self.runner_sha=sha(self.runner.read_bytes())
    @classmethod
    def installed(cls):
        app=Path(os.environ["LOCALAPPDATA"])/"Programs"
        return cls(app/"CriaChatStudio/runtime-0.12.21-amd64/node.exe",
                   app/"RIP Studio Alpha10 Piloto/resources/app/src/core/cloner.js")
    def run(self,payload,ctx):
        if type(payload) is not dict or set(payload)!={"request_id","files"} or payload["request_id"]!="megavisi-phase1":
            raise PermissionError("request not scoped")
        files=metadata(payload["files"])
        if ctx.cancel.is_set():raise ValueError("cancelled")
        if self.stats!=[(p.stat().st_size,p.stat().st_mtime_ns) for p in (self.node,self.module,self.runner)] or sha(self.runner.read_bytes())!=self.runner_sha:
            raise PermissionError("source changed")
        # Only fixed executable, runner, pinned installed module and metadata DTO.
        content=subprocess.run([str(self.node),str(self.runner),str(self.module),RIP_SHA],
             input=canonical({"files":files}),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
             shell=False,timeout=4,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if ctx.cancel.is_set():raise ValueError("cancelled")
        if len(content.stdout)>4096:raise ValueError("oversize native output")
        v=json.loads(content.stdout)
        if (set(v)!={"schema","platform","confidence","totalFiles","totalBytes","dataFiles"} or
           v["schema"]!="rip-clone-report/1" or type(v["platform"]) is not str or len(v["platform"])>60 or
           type(v["confidence"]) not in (int,float) or not math.isfinite(v["confidence"]) or not 0<=v["confidence"]<=1 or
           type(v["totalFiles"]) is not int or v["totalFiles"]!=len(files) or
           type(v["totalBytes"]) is not int or v["totalBytes"]!=sum(x["size"] for x in files) or
           type(v["dataFiles"]) is not int or not 0<=v["dataFiles"]<=len(files)):
            raise ValueError("native report inconsistent")
        return {**v,"request_id":payload["request_id"],"admitted_for_development":False,
                "fresh":True,"native_called":True,"proof_scope":"supplied_metadata_only","source_changes":0,
                "source_sha256":RIP_SHA,"input_sha256":sha(canonical(files))}
    def operation(self):
        return Operation(OP,"Inventário de metadados RIP cloner nativo",SCHEMA,self.run,
                         mutates=False,provenance="RIP Alpha10 pinned createCloner.report; metadata DTO only")

class Client:
    """One ephemeral actual Forja Digital LocalServer and one known operation.
    Token never printed, no persistent listening service or arbitrary calls.
    """
    def __init__(self,provider):
        check_server();self.provider=provider
    def request(self,sv,method,path,body=None,auth=True):
        headers={"Authorization":"Bearer "+sv.token} if auth else {}
        if body is not None:headers["Content-Type"]="application/json"
        c=http.client.HTTPConnection("127.0.0.1",sv.server_port,timeout=5)
        try:
            c.request(method,path,body=canonical(body) if body is not None else None,headers=headers)
            response=c.getresponse();raw=response.read(32769)
            if len(raw)>32768:raise ValueError("oversize API response")
            return response.status,json.loads(raw)
        finally:c.close()
    def report(self,files,request_id="megavisi-phase1"):
        if request_id!="megavisi-phase1":raise PermissionError("ungranted mission")
        safe=metadata(files)
        with LocalServer(operations=[self.provider.operation()],scope={OP}) as sv:
            th=threading.Thread(target=sv.serve_forever,daemon=True);th.start()
            try:
                status,caps=self.request(sv,"GET","/api/capabilities")
                if status!=200 or [x["id"] for x in caps.get("operations",[])]!=[OP]:
                    raise PermissionError("catalog not scoped")
                status,contract=self.request(sv,"GET","/openapi.json")
                if status!=200:raise RuntimeError("OpenAPI discovery failed")
                status,job=self.request(sv,"POST","/api/jobs",{"operation":OP,"input":{"request_id":request_id,"files":safe}})
                if status!=202 or job.get("operation")!=OP:raise RuntimeError("New API did not admit metadata job")
                jid=job["id"]
                if not re.fullmatch(r"[a-f0-9]{24}",jid):raise ValueError("bad job id")
                deadline=time.monotonic()+8
                while True:
                    st,r=self.request(sv,"GET","/api/jobs/"+jid)
                    if st!=200 or r.get("id")!=jid or r.get("operation")!=OP:raise RuntimeError("uncorrelated receipt")
                    if r.get("status")=="completed":break
                    if r.get("status") not in ("queued","running") or time.monotonic()>=deadline:
                        raise RuntimeError("metadata job did not complete")
                    time.sleep(.05)
                out=r["result"]
                if out["request_id"]!=request_id or out["input_sha256"]!=sha(canonical(safe)):
                    raise RuntimeError("result not correlated")
                receipt={"schema":"newapi.rip-cloner-receipt/1","operation":OP,"job_id":jid,
                         "state":"completed","scope":"read_only_supplied_metadata","request_id":request_id,
                         "admitted_for_development":False,"api_contract_sha256":sha(canonical(contract)),
                         "result_sha256":sha(canonical(out)),"fresh":True}
                return {**out,"newapi_receipt":{**receipt,"receipt_id":sha(canonical(receipt))}}
            finally:sv.shutdown();th.join(5)
def report(files,request_id="megavisi-phase1"):
    return Client(NativeReport.installed()).report(files,request_id)
