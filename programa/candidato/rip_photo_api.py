"""New API fixed RIP photo.source capability for MegaVisi visual template.
No compiler, shell, file writes, image/raw source, edited source, or IPC.
"""
from __future__ import annotations
import json,os,re,subprocess,threading,time
from pathlib import Path
from server import LocalServer,Operation,object_schema
from rip_cloner_api import Client,check_server,file_pin,canonical,sha,NODE_SHA

HERE=Path(__file__).resolve().parent
OP="rip.photo.source"
PHOTO_SHA="cce39febc8f356eb69b0954609b75346b3c2f9844f236f8c04022cbf12a2c082"
MAX_BOXES=12
TEXT=re.compile(r"[\w .,!?:;()+%/-]{1,160}\Z",re.UNICODE)
SCHEMA=object_schema({"request_id":{"type":"string","enum":["megavisi-phase1"]},
    "layout_id":{"type":"string","enum":["megavisi-ui-v1"]},
    "lang":{"type":"string","enum":["CS"]},
    "boxes":{"type":"array","minItems":1,"maxItems":MAX_BOXES,"items":object_schema({
        "rect":{"type":"array","minItems":4,"maxItems":4,"items":{"type":"integer","minimum":0,"maximum":4096}},
        "text":{"type":"string","minLength":1,"maxLength":160},
        "action":{"type":"string","minLength":1,"maxLength":160}})}})

def validate_boxes(boxes):
    if type(boxes) is not list or not 1<=len(boxes)<=MAX_BOXES:raise ValueError("bounded boxes")
    result=[]
    for b in boxes:
        if type(b) is not dict or set(b)!={"rect","text","action"}:raise ValueError("closed layout")
        r=b["rect"]
        if type(r) is not list or len(r)!=4 or any(type(n) is not int or n<0 or n>4096 for n in r):raise ValueError("invalid rectangle")
        x,y,w,h=r
        if w<1 or h<1 or x+w>4096 or y+h>4096:raise ValueError("rectangle outside bound")
        for k in ("text","action"):
            if not isinstance(b[k],str) or not TEXT.fullmatch(b[k]) or any(ord(c)<32 for c in b[k]):raise ValueError("plaintext labels only")
        result.append({"rect":list(r),"text":b["text"],"action":b["action"]})
    return result

class NativeSource:
    def __init__(self,node,module,runner=HERE/"rip_photo_runner.cjs"):
        self.node=file_pin(node,NODE_SHA);self.module=file_pin(module,PHOTO_SHA);self.runner=Path(runner).resolve(strict=True)
        self.stats=[(p.stat().st_size,p.stat().st_mtime_ns) for p in (self.node,self.module,self.runner)]
        self.runner_sha=sha(self.runner.read_bytes())
    @classmethod
    def installed(cls):
        app=Path(os.environ["LOCALAPPDATA"])/"Programs"
        return cls(app/"CriaChatStudio/runtime-0.12.21-amd64/node.exe",app/"RIP Studio Alpha10 Piloto/resources/app/src/foto.cjs")
    def run(self,p,ctx):
        if type(p) is not dict or set(p)!={"request_id","layout_id","lang","boxes"} or p["request_id"]!="megavisi-phase1" or p["layout_id"]!="megavisi-ui-v1" or p["lang"]!="CS":raise PermissionError("scope not granted")
        boxes=validate_boxes(p["boxes"])
        if ctx.cancel.is_set():raise ValueError("cancelled")
        if self.stats!=[(q.stat().st_size,q.stat().st_mtime_ns) for q in (self.node,self.module,self.runner)] or sha(self.runner.read_bytes())!=self.runner_sha:raise PermissionError("source changed")
        completed=subprocess.run([str(self.node),str(self.runner),str(self.module),PHOTO_SHA],input=canonical({"lang":"CS","boxes":boxes}),
                                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=4,check=True,shell=False,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if ctx.cancel.is_set():raise ValueError("cancelled")
        if len(completed.stdout)>24000:raise ValueError("native source too large")
        native=json.loads(completed.stdout);source=native.get("source")
        if (set(native)!={"source","lang","visual_only"} or native["lang"]!="CS" or native["visual_only"] is not True or
                not isinstance(source,str) or len(source)>16000 or source.count("MessageBox.Show(")!=len(boxes) or
                not source.startswith("using System;using System.Drawing;using System.Windows.Forms;") or
                not source.endswith("};Application.Run(f);}}")):
            raise ValueError("native source differs from template")
        result={"schema":"newapi.rip-photo-source/1","request_id":p["request_id"],"layout_id":p["layout_id"],
                "lang":"CS","visual_only":True,"native_called":True,"source":source,"source_sha256":sha(source.encode()),
                "module_sha256":PHOTO_SHA,"input_sha256":sha(canonical(p)),"compiled":False,"source_changes":0,
                "admitted_to_general_development":False}
        return result
    def operation(self):
        return Operation(OP,"Gerar código visual limitado pelo RIP foto.source",SCHEMA,self.run,
                         mutates=False,provenance="RIP Alpha10 pinned foto.source; synthetic layout only")

def photo_source(boxes,provider=None):
    check_server();provider=provider or NativeSource.installed()
    p={"request_id":"megavisi-phase1","layout_id":"megavisi-ui-v1","lang":"CS","boxes":validate_boxes(boxes)}
    with LocalServer(operations=[provider.operation()],scope={OP}) as sv:
        thread=threading.Thread(target=sv.serve_forever,daemon=True);thread.start()
        try:
            client=Client.__new__(Client)
            st,caps=client.request(sv,"GET","/api/capabilities")
            if st!=200 or [x["id"] for x in caps["operations"]]!=[OP]:raise PermissionError("catalog scope")
            st,contract=client.request(sv,"GET","/openapi.json")
            if st!=200:raise RuntimeError("OpenAPI unavailable")
            st,j=client.request(sv,"POST","/api/jobs",{"operation":OP,"input":p})
            if st!=202 or j.get("operation")!=OP:raise RuntimeError("job not admitted")
            jid=j["id"];deadline=time.monotonic()+8
            if not re.fullmatch("[a-f0-9]{24}",jid):raise ValueError("bad job id")
            while True:
                st,r=client.request(sv,"GET","/api/jobs/"+jid)
                if st!=200 or r.get("id")!=jid or r.get("operation")!=OP:raise RuntimeError("correlation failure")
                if r["status"]=="completed":break
                if r["status"] not in ("queued","running") or time.monotonic()>=deadline:raise RuntimeError("job not completed")
                time.sleep(.05)
            out=r["result"]
            if out["input_sha256"]!=sha(canonical(p)):raise RuntimeError("input not correlated")
            receipt={"schema":"newapi.rip-photo-source-receipt/1","job_id":jid,"operation":OP,"state":"completed",
                "source_sha256":out["source_sha256"],"openapi_sha256":sha(canonical(contract)),"visual_only":True,"compiled":False}
            return {**out,"newapi_receipt":{**receipt,"receipt_id":sha(canonical(receipt))}}
        finally:sv.shutdown();thread.join(5)
