"""Client of perception.rpc.v1. No network access beyond fixed loopback engines."""
import base64
import io
import json
import re
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from PIL import Image
VERSION="perception.rpc.v1"
MAX_BYTES=4*1024*1024
PORTS={"ota":18741,"ocrota":18742,"votra":18743}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
class PerceptionUnavailable(RuntimeError):pass
def png(path):
    with Image.open(path) as im:
        if min(im.size)<8 or im.width*im.height>1048576:raise ValueError("Imagem fora do limite SDK")
        b=io.BytesIO();im.convert("RGB").save(b,format="PNG")
    if b.tell()>MAX_BYTES*3//4:raise ValueError("PNG excede limite")
    return base64.b64encode(b.getvalue()).decode("ascii")
def call(engine,operation,payload,token,*,timeout=10):
    if engine not in PORTS or not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token):
        raise ValueError("Motor ou token inválido")
    if not isinstance(operation,str) or not isinstance(payload,dict):raise ValueError("Operação inválida")
    data=json.dumps({"protocol":VERSION,"operation":operation,"payload":payload},allow_nan=False,separators=(",",":")).encode()
    if len(data)>MAX_BYTES:raise ValueError("Solicitação acima do limite")
    req=Request(f"http://127.0.0.1:{PORTS[engine]}/v1/invoke",data=data,headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=timeout) as response:
            body=response.read(MAX_BYTES+1)
    except (HTTPError,URLError,TimeoutError,OSError) as e:raise PerceptionUnavailable("Motor local indisponível ou solicitação recusada") from None
    if len(body)>MAX_BYTES:raise PerceptionUnavailable("Resposta excede limite")
    try:r=json.loads(body)
    except (ValueError,UnicodeError):raise PerceptionUnavailable("Resposta inválida") from None
    if not isinstance(r,dict) or r.get("protocol")!=VERSION or r.get("engine")!=engine or r.get("operation")!=operation or r.get("ok") is not True or r.get("execution_authorized") is not False or not isinstance(r.get("result"),dict):
        raise PerceptionUnavailable("Contrato de resposta inválido")
    return r["result"]
