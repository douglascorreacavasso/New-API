"""Launch candidate explicitly: local loopback only, no arbitrary file access or CORS."""
import argparse,json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from bridge import Corridor
HERE=Path(__file__).resolve().parent
ASSETS={"/":("index.html","text/html; charset=utf-8"),"/index.html":("index.html","text/html; charset=utf-8"),"/integration.css":("integration.css","text/css; charset=utf-8"),"/ui.js":("ui.js","text/javascript; charset=utf-8"),"/prototipo/cria.css":("../prototipo/cria.css","text/css; charset=utf-8"),"/programa/prototipo/cria.css":("../prototipo/cria.css","text/css; charset=utf-8")}
def new_server(corridor,port):
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*a):pass
  def send(self,status,body,mime="application/json; charset=utf-8"):
   self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(body)))
   self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
   self.send_header("Content-Security-Policy","default-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
   self.end_headers();self.wfile.write(body)
  def json(self,status,j):self.send(status,json.dumps(j,ensure_ascii=False,allow_nan=False).encode())
  def host_ok(self):return self.headers.get("Host")==f"127.0.0.1:{self.server.server_address[1]}"
  def do_GET(self):
   if not self.host_ok():return self.json(403,{"error":"local_host_only"})
   if self.path=="/api/contract":return self.json(200,corridor.info())
   if self.path in ASSETS:
    name,mime=ASSETS[self.path];return self.send(200,(HERE/name).read_bytes(),mime)
   return self.json(404,{"error":"route_not_found"})
  def do_POST(self):
   if not self.host_ok() or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_address[1]}":return self.json(403,{"error":"local_origin_only"})
   if self.path!="/api/run":return self.json(404,{"error":"route_not_found"})
   if self.headers.get("Content-Type")!="application/json" or self.headers.get("Transfer-Encoding"):return self.json(400,{"error":"content_type"})
   try:
    n=int(self.headers.get("Content-Length","0"))
    if not 0<n<=8192:raise ValueError()
    r=json.loads(self.rfile.read(n))
    if not isinstance(r,dict) or set(r)!={"values","scenario"} or not isinstance(r["scenario"],str):raise ValueError()
    x=corridor.run(r["values"],r["scenario"])
    return self.json(200,x)
   except (ValueError,TypeError,KeyError):return self.json(400,{"error":"request_schema"})
 return HTTPServer(("127.0.0.1",port),Handler)
def main():
 p=argparse.ArgumentParser();p.add_argument("--eco-root",type=Path,required=True);p.add_argument("--pacto-file",type=Path,required=True);p.add_argument("--port",type=int,default=8769);q=p.parse_args()
 if not 1<=q.port<=65535:raise ValueError("invalid port")
 c=Corridor(q.eco_root,q.pacto_file);server=new_server(c,q.port)
 print(f"Ready local fixture http://127.0.0.1:{server.server_address[1]}",flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=="__main__":main()
