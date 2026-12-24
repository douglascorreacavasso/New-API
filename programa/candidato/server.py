"""Forja Digital: fixed in-process operations, bound to IPv4 loopback."""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass, field
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import secrets
import threading

BASE = Path(__file__).resolve().parent
VERSION = "0.1.0"
MAX_BODY = 16384
MAX_RESULT = 32768
QUEUE_LIMIT = 8
JOB_LIMIT = 64

ACTIVE = {"queued", "running"}
FIXTURE_SET = "fixture.document.rename"
SECURITY = {"security": [{"localBearer": []}]}


class Fault(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def fail(status, code, message):
    raise Fault(status, code, message)


def encode(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


def decode(raw):
    def pairs(seq):
        result = {}
        for key, value in seq:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    def bad(_):
        raise ValueError("non-finite")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad)


def object_schema(fields, required=None):
    return {"type": "object", "properties": fields,
            "required": list(fields) if required is None else required, "additionalProperties": False}


def validate(value, schema, level=0):
    """Validate the closed schema subset used by the fixed operation registry."""
    if level > 12:
        return False
    if "enum" in schema and not any(type(value) is type(c) and value == c for c in schema["enum"]):
        return False
    kind = schema["type"]
    if kind == "object":
        properties = schema.get("properties", {})
        return (type(value) is dict and set(schema.get("required", ())) <= set(value)
                and set(value) <= set(properties)
                and all(validate(item, properties[key], level+1) for key, item in value.items()))
    if kind == "array":
        return (type(value) is list and schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 64)
                and all(validate(item, schema["items"], level+1) for item in value))
    if kind == "string":
        return (type(value) is str and schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 256)
                and ("pattern" not in schema or re.fullmatch(schema["pattern"], value) is not None))
    if kind in {"number", "integer"}:
        return ((type(value) is int or (kind == "number" and type(value) is float and math.isfinite(value)))
                and schema.get("minimum", -1e12) <= value <= schema.get("maximum", 1e12))
    if kind == "boolean":
        return type(value) is bool
    return False


@dataclass(frozen=True)
class Operation:
    id: str
    summary: str
    schema: dict
    run: object
    mutates: bool = False
    provenance: str = "builtin: Forja Digital synthetic fixture"

    def describe(self):
        return {"id": self.id, "summary": self.summary, "schema": self.schema,
                "mutates": self.mutates, "provenance": self.provenance}


@dataclass
class Context:
    cancel: threading.Event = field(default_factory=threading.Event)


@dataclass
class Job:
    id: str
    operation: Operation
    payload: dict
    ctx: Context = field(default_factory=Context)
    status: str = "queued"
    revision: int = 1
    result: dict | None = None
    error: dict | None = None
    undo: tuple | None = None

    def view(self):
        value = {"id": self.id, "operation": self.operation.id, "status": self.status, "revision": self.revision}
        if self.result is not None:
            value["result"] = self.result
        if self.error is not None:
            value["error"] = self.error
        return value


def initial_operations():
    def checks(payload, ctx):
        observed = 0
        for _ in range(payload["steps"]):
            if ctx.cancel.wait(.025):
                break
            observed += 1
        return {"checks": observed, "fixture": "fila-sintetica"}
    return [
        Operation("fixture.document.read", "Ler documento sintético em memória", object_schema({}), lambda p,c: {}),
        Operation(FIXTURE_SET, "Alterar nome do documento sintético em memória (reversível)", object_schema({
            "title": {"type":"string", "minLength": 1, "maxLength":48, "pattern":r"^[A-Za-z0-9 À-ÿ_-]+$"}
        }), lambda p,c: p, mutates=True),
        Operation("fixture.check.batch", "Validar lote demonstrativo cancelável", object_schema({
            "steps": {"type":"integer", "minimum":1, "maximum":80}
        }), checks),
    ]


def registry():
    result = initial_operations()
    for name in ("local.adapters", "learning"):
        from importlib import import_module
        module = import_module(name)
        for definition in module.operations():
            op = Operation(**definition)
            if op.mutates:
                raise ValueError("adapter side effects not supported")
            result.append(op)
    return result


class Engine:
    def __init__(self, operations):
        self.operations = {op.id: op for op in operations}
        if len(self.operations) != len(operations):
            raise ValueError("duplicate operation")
        for op in operations:
            if not re.fullmatch(r"[a-z][a-z0-9_.-]{2,79}", op.id):
                raise ValueError("invalid operation id")
        self.cv = threading.Condition()
        self.pending = deque()
        self.jobs = {}
        self.events = deque(maxlen=128)
        self.seq = 0
        self.title = "Documento inicial"
        self.fixture_version = 0
        self.closed = False
        self.worker = threading.Thread(target=self._work, daemon=True, name="forja-worker")
        self.worker.start()

    def _log(self, job, transition):
        self.seq += 1
        self.events.append({"seq":self.seq, "event":transition, "operation":job.operation.id, "job_id":job.id})

    def _status(self, job, status):
        job.status = status
        job.revision += 1
        self._log(job, status)

    def submit(self, data, scope=None):
        if type(data) is not dict or set(data) != {"operation","input"} or type(data["operation"]) is not str:
            fail(400, "invalid_job", "Informe uma operação e a entrada.")
        op = self.operations.get(data["operation"])
        if op is None:
            fail(404, "unknown_operation", "Operação não cadastrada.")
        if scope is not None and op.id not in scope:
            fail(403, "operation_scope", "Token sem permissão para esta operação.")
        if not validate(data["input"], op.schema):
            fail(422, "invalid_input", "Entrada não atende ao contrato da operação.")
        with self.cv:
            if self.closed or len(self.pending) >= QUEUE_LIMIT:
                fail(429, "queue_full", "Fila cheia.")
            if len(self.jobs) >= JOB_LIMIT:
                old = next((key for key, job in self.jobs.items() if job.status not in ACTIVE), None)
                if old is None:
                    fail(429, "queue_full", "Fila cheia.")
                del self.jobs[old]
            job = Job(secrets.token_hex(12), op, data["input"])
            self.jobs[job.id] = job
            self.pending.append(job)
            self._log(job, "queued")
            self.cv.notify()
            return job.view()

    def get(self, ident, action=None, scope=None):
        with self.cv:
            job = self.jobs.get(ident)
            if job is None:
                fail(404, "unknown_job", "Tarefa não encontrada.")
            if scope is not None and job.operation.id not in scope:
                fail(403, "operation_scope", "Token sem permissão para esta operação.")
            if action == "cancel":
                if job.status not in ACTIVE:
                    fail(409, "not_active", "A tarefa já terminou.")
                job.ctx.cancel.set()
                if job.status == "queued":
                    self.pending.remove(job)
                    job.payload = {}
                    self._status(job, "cancelled")
            elif action == "rollback":
                if job.status != "completed" or job.undo is None or job.undo[1] != self.fixture_version:
                    fail(409, "rollback_unavailable", "Rollback indisponível: tarefa sem efeito ou revisão superada.")
                self.title = job.undo[0]
                self.fixture_version += 1
                job.result = {"title":self.title, "fixture_revision":self.fixture_version}
                job.undo = None
                self._status(job, "rolled_back")
            return job.view()

    def _work(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.pending or self.closed)
                if self.closed:
                    return
                job = self.pending.popleft()
                self._status(job, "running")
            try:
                result = job.operation.run(job.payload, job.ctx)
                if type(result) is not dict or len(encode(result)) > MAX_RESULT:
                    raise ValueError("bad result")
            except Exception:
                result = None
            with self.cv:
                job.payload = {}
                if self.closed or job.ctx.cancel.is_set():
                    self._status(job, "cancelled")
                elif result is None:
                    job.error = {"code":"operation_failed", "message":"Falha controlada na execução."}
                    self._status(job, "failed")
                else:
                    if job.operation.id == FIXTURE_SET:
                        previous = self.title
                        self.title = result["title"]
                        self.fixture_version += 1
                        job.undo = (previous, self.fixture_version)
                    if job.operation.id in (FIXTURE_SET, "fixture.document.read"):
                        result = {"title":self.title, "fixture_revision":self.fixture_version}
                    job.result = result
                    self._status(job, "completed")

    def close(self):
        with self.cv:
            self.closed = True
            for job in self.jobs.values():
                if job.status in ACTIVE:
                    job.ctx.cancel.set()
            self.cv.notify_all()
        self.worker.join(timeout=3)


def openapi(engine, scope):
    def route(method, summary, status, body=None, path=False):
        details = {"summary":summary, **SECURITY, "responses": {str(status): {"description":"Resposta válida"},
                  "default":{"description":"Erro sanitizado"}}}
        if body is not None:
            details["requestBody"] = {"required":True,"content":{"application/json":{"schema":body}}}
        if path:
            details["parameters"] = [{"name":"id","in":"path","required":True,"schema":{"type":"string","pattern":"^[a-f0-9]{24}$"}}]
        return {method:details}
    choices = [object_schema({"operation":{"type":"string","enum":[op.id]},"input":op.schema})
               for op in engine.operations.values() if scope is None or op.id in scope]
    return {"openapi":"3.1.0","info":{"title":"New API — Forja Digital","version":VERSION},
            "servers":[{"url":"/"}],"components":{"securitySchemes":{"localBearer":{"type":"http","scheme":"bearer"}}},
            "paths":{"/api/capabilities":route("get","Capacidades registradas",200),
                     "/api/events":route("get","Eventos sanitizados",200),
                     "/api/jobs":route("post","Enviar operação",202,{"oneOf":choices} if choices else {"not": {}}),
                     "/api/jobs/{id}":{**route("get","Consultar tarefa",200,path=True),**route("delete","Cancelar tarefa",200,path=True)},
                     "/api/jobs/{id}/rollback":route("post","Reverter fixture quando não superada",200,object_schema({}),True)}}


class LocalServer(ThreadingHTTPServer):
    request_queue_size = 16
    daemon_threads = True

    def __init__(self, port=0, operations=None, token=None, scope=None, enable_contract_editor=False):
        self.slots = threading.BoundedSemaphore(16)
        self.token = token or secrets.token_urlsafe(32)
        self.scope = frozenset(scope) if scope is not None else None
        self.contract_editor = None
        if enable_contract_editor:
            from contract_editor_recovery import ContractStore
            self.contract_editor = ContractStore(validate, encode)
        self.engine = Engine(registry() if operations is None else operations)
        try:
            if self.scope is not None and not self.scope <= self.engine.operations.keys():
                raise ValueError("unknown scoped operation")
            super().__init__(("127.0.0.1", port), Handler)
        except Exception:
            self.engine.close()
            raise

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def server_close(self):
        super().server_close()
        self.engine.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "ForjaDigital"
    sys_version = ""
    timeout = 3
    assets = {"/":("index.html","text/html; charset=utf-8"),
              "/app.js":("app.js","text/javascript; charset=utf-8"),
              "/style.css":("style.css","text/css; charset=utf-8"),
              "/contracts-editor":("contracts-editor.html","text/html; charset=utf-8"),
              "/contracts-editor.js":("contracts-editor.js","text/javascript; charset=utf-8"),
              "/contracts-editor.css":("contracts-editor.css","text/css; charset=utf-8")}

    def log_message(self, *_):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error":{"code":"http_error","message":"Método ou requisição inválida."}})

    def reply(self, status, payload, mime="application/json; charset=utf-8"):
        raw = encode(payload) if type(payload) is dict else payload
        self.close_connection = True
        self.send_response(status)
        for key, value in {
            "Content-Type":mime, "Content-Length":str(len(raw)), "Connection":"close",
            "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff", "X-Frame-Options":"DENY",
            "Referrer-Policy":"no-referrer",
            "Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        }.items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def one(self, field):
        values = self.headers.get_all(field, [])
        if len(values) > 1:
            fail(400, "invalid_headers", "Cabeçalho ambíguo.")
        return values[0] if values else None

    def body(self):
        if self.one("Content-Type") != "application/json":
            fail(415, "invalid_content_type", "Use application/json.")
        length = self.one("Content-Length")
        if length is None or not re.fullmatch(r"[0-9]{1,8}", length):
            fail(400, "invalid_body", "Tamanho JSON inválido.")
        if not 2 <= int(length) <= MAX_BODY:
            fail(413, "body_size", "Tamanho JSON fora do limite.")
        raw = self.rfile.read(int(length))
        try:
            if len(raw) != int(length):
                raise ValueError
            return decode(raw)
        except (ValueError, RecursionError):
            fail(400, "invalid_json", "JSON inválido.")

    def route(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.one("Host") != host:
            fail(403, "invalid_host", "Use a origem de loopback anunciada no terminal.")
        origin = self.one("Origin")
        if origin is not None and origin != "http://" + host:
            fail(403, "invalid_origin", "Origem não permitida.")
        if self.headers.get_all("Transfer-Encoding"):
            fail(400, "invalid_headers", "Transfer-Encoding não permitido.")
        length = self.one("Content-Length")
        if self.command in ("GET","DELETE") and length not in (None,"0"):
            fail(400, "invalid_body", "Método sem corpo.")
        if self.command == "GET" and self.path in self.assets:
            if self.path.startswith("/contracts-editor") and self.server.contract_editor is None:
                fail(404, "not_found", "Rota não disponível.")
            file, mime = self.assets[self.path]
            try:
                raw = (BASE/"web"/file).read_bytes()
            except FileNotFoundError:
                fail(404, "asset_unavailable", "Recurso visual não incluído.")
            if self.path == "/" and self.server.contract_editor is not None:
                raw=raw.replace(b'<button id="access"',b'<a href="/contracts-editor" class="tool">Editor de contratos (candidato)</a><button id="access"',1)
            self.reply(200, raw, mime)
            return
        supplied = self.one("Authorization") or ""
        if not compare_digest(supplied.encode(), ("Bearer " + self.server.token).encode()):
            fail(401, "authentication_required", "Token local necessário.")
        engine = self.server.engine
        scope = self.server.scope
        if self.path == "/api/contracts-editor" or self.path.startswith("/api/contracts-editor/"):
            if self.server.contract_editor is None:
                fail(404, "not_found", "Rota não disponível.")
            if scope is not None:
                fail(403, "operation_scope", "Token restrito não habilita editor.")
            from contract_editor_recovery import EditorFault
            try:
                status, result = self.server.contract_editor.dispatch(self.command,self.path,self.body() if self.command=="POST" else None)
            except EditorFault as e:
                fail(e.status,e.code,e.message)
            return self.reply(status,result)
        if self.command == "GET" and self.path == "/api/capabilities":
            return self.reply(200, {"operations":[op.describe() for op in engine.operations.values() if scope is None or op.id in scope]})
        if self.command == "GET" and self.path == "/openapi.json":
            return self.reply(200, openapi(engine, scope))
        if self.command == "GET" and self.path == "/api/events":
            with engine.cv:
                events = [x for x in engine.events if scope is None or x["operation"] in scope]
            return self.reply(200, {"events":events})
        if self.command == "POST" and self.path == "/api/jobs":
            return self.reply(202, engine.submit(self.body(), scope))
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{24})(/rollback)?", self.path)
        if match:
            key, rollback = match.groups()
            if self.command == "POST" and rollback:
                if self.body() != {}:
                    fail(422, "invalid_input", "Rollback aceita somente objeto vazio.")
                return self.reply(200, engine.get(key, "rollback", scope))
            if self.command in ("GET","DELETE") and not rollback:
                return self.reply(200, engine.get(key,"cancel" if self.command == "DELETE" else None, scope))
        fail(404, "not_found", "Rota não disponível.")

    def dispatch(self):
        try:
            self.route()
        except Fault as e:
            self.reply(e.status, {"error":{"code":e.code,"message":e.message}})
        except TimeoutError:
            self.reply(408, {"error":{"code":"timeout","message":"Tempo de leitura esgotado."}})

    do_GET = do_POST = do_DELETE = dispatch


def self_test():
    from http.client import HTTPConnection
    with LocalServer() as app:
        thread = threading.Thread(target=app.serve_forever, daemon=True)
        thread.start()
        conn = HTTPConnection("127.0.0.1", app.server_port, timeout=4)
        def call(method, route, status, data=None):
            head = {"Authorization": "Bearer " + app.token}
            if data is not None:
                head["Content-Type"] = "application/json"
            conn.request(method, route, None if data is None else encode(data), head)
            reply = conn.getresponse()
            body = reply.read()
            if reply.status != status:
                raise RuntimeError("unexpected HTTP result")
            return decode(body) if "application/json" in reply.getheader("Content-Type") else body

        try:
            if b"Forja Digital" not in call("GET", "/", 200):
                raise RuntimeError("application UI missing")
            caps = call("GET","/api/capabilities",200)["operations"]
            if {op["id"] for op in caps} != set(app.engine.operations) or len(caps) < 8:
                raise RuntimeError("adapter package incomplete")
            job = call("POST","/api/jobs",202,{"operation":"fixture.document.rename","input":{"title":"CI fixture"}})
            import time
            for _ in range(100):
                path = "/api/jobs/" + job["id"]
                current = call("GET",path,200)
                if current["status"] == "completed":
                    break
                time.sleep(.01)
            else:
                raise RuntimeError("job did not complete")
            if call("POST",path+"/rollback",200,{})["result"]["title"] != "Documento inicial":
                raise RuntimeError("rollback failed")
            print("PASS localhost UI, 8 registered operations, fixture job and rollback; no token logged.")
        finally:
            conn.close()
            app.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0, help="porta loopback; 0 escolhe uma livre")
    parser.add_argument("--allow-operation", action="append", help="permita apenas IDs explícitos; repita para adicionar")
    parser.add_argument("--contracts-editor", action="store_true", help="editor sintético de recuperação, opt-in, em memória")
    parser.add_argument("--self-test", action="store_true", help="exercita UI e fila local descartável sem imprimir token")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    with LocalServer(port=args.port, scope=args.allow_operation, enable_contract_editor=args.contracts_editor) as app:
        print(f"Forja Digital: http://127.0.0.1:{app.server_port}/", flush=True)
        if args.contracts_editor:
            print(f"Editor sintético local: http://127.0.0.1:{app.server_port}/contracts-editor", flush=True)
        print(f"Token local (apenas nesta sessão): {app.token}", flush=True)
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
