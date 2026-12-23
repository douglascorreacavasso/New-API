"""Telegram Bot API connector for the opt-in New API candidate.
Only official Bot API methods, no account/session automation."""
import argparse
from contextlib import closing
import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from server import LocalServer, Operation, object_schema

MAX_REPLY = 256 * 1024
Methods = {"getMe", "getWebhookInfo", "getUpdates", "sendMessage"}

class ApiFailure(Exception):
    def __init__(self, status, retry_after=None):
        self.status = status
        self.retry_after = retry_after
        super().__init__("Telegram request failed")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class TelegramTransport:
    def __init__(self, token):
        if not isinstance(token, str) or not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,100}", token):
            raise ValueError("Bot token ausente ou invalido")
        self._token = token
        self._opener = build_opener(NoRedirect())
    def __call__(self, method, payload):
        if method not in Methods:
            raise ValueError("method not permitted")
        # No redirect, no user-supplied URL, never return or log URL/token.
        req = Request("https://api.telegram.org/bot" + self._token + "/" + method,
                      data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"},
                      method="POST")
        try:
            with self._opener.open(req, timeout=payload.get("timeout", 0) + 10) as r:
                body = r.read(MAX_REPLY + 1); status = r.status
        except HTTPError as e:
            status = e.code
            body = e.read(MAX_REPLY + 1)
        except Exception:
            raise ApiFailure(0) from None
        try:
            if len(body)>MAX_REPLY: raise ValueError()
            d=json.loads(body)
            if status==200 and d.get("ok") is True: return d["result"]
            retry=d.get("parameters", {}).get("retry_after")
            raise ApiFailure(int(d.get("error_code",status)), retry if type(retry) is int else None)
        except ApiFailure: raise
        except Exception: raise ApiFailure(status if status!=200 else 0) from None

def failure(e):
    names = {401:"unauthorized",403:"forbidden",409:"conflict",429:"rate_limited",0:"transport_unknown"}
    result={"ok":False,"status":e.status,"code":names.get(e.status,"request_failed")}
    if type(e.retry_after) is int and e.retry_after>=0: result["retry_after"]=e.retry_after
    return result

class TelegramConnector:
    def __init__(self, transport, allowed_chat, ledger, *, allow_send=False, allow_poll=False):
        self.transport=transport
        self.chat=allowed_chat
        if not isinstance(allowed_chat,int) or isinstance(allowed_chat,bool) or not allowed_chat:
            raise ValueError("Configure chat explicitamente")
        self.ledger=Path(ledger)
        # Local ledger must not be world-readable on POSIX; Windows inherits
        # the ACL of the owner-only directory selected by the operator.
        if not self.ledger.exists():
            fd=os.open(self.ledger,os.O_CREAT | os.O_EXCL | os.O_WRONLY,0o600)
            os.close(fd)
        if os.name!="nt" and self.ledger.stat().st_mode & 0o077:
            raise ValueError("Ledger must be owner-only")
        self.allow_send=allow_send
        self.allow_poll=allow_poll
        # A local owner-only directory is required by deployment instructions.
        with closing(sqlite3.connect(self.ledger)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS outbound(id TEXT PRIMARY KEY, digest TEXT NOT NULL, state TEXT NOT NULL, message_id INTEGER)")
    def call(self, method, payload, ctx):
        for attempt in range(2):
            if ctx.cancel.is_set(): raise ApiFailure(0)
            try: return self.transport(method,payload)
            except ApiFailure as e:
                # Never retry transport ambiguity, 401/403, webhook conflict or other errors.
                # Retry only explicit Telegram rate limit with a bounded delay.
                if e.status==429 and type(e.retry_after) is int and 0<=e.retry_after<=5 and not attempt:
                    if not ctx.cancel.wait(e.retry_after): continue
                raise
    def me(self,p,ctx):
        try:
            r=self.call("getMe",{},ctx)
            return {"ok":True,"id":r["id"],"is_bot":r.get("is_bot") is True,"username":r.get("username")}
        except ApiFailure as e: return failure(e)
    def webhook(self,p,ctx):
        try:
            r=self.call("getWebhookInfo",{},ctx)
            return {"ok":True,"webhook_configured":bool(r.get("url")), "pending":r.get("pending_update_count",0)}
        except ApiFailure as e: return failure(e)
    def poll(self,p,ctx):
        if not self.allow_poll or p.get("confirm_polling") is not True: return {"ok":False,"code":"polling_not_authorized"}
        if p["offset"] and p.get("confirm_ack") is not True: return {"ok":False,"code":"offset_ack_required"}
        try:
            info=self.call("getWebhookInfo",{},ctx)
            if info.get("url"): return {"ok":False,"code":"webhook_active"}
            updates=self.call("getUpdates",{"offset":p["offset"],"timeout":p["timeout"],"limit":5,"allowed_updates":["message"]},ctx)
            result=[]
            for u in updates:
                m=u.get("message",{})
                if m.get("chat",{}).get("id")==self.chat and m.get("chat",{}).get("type")=="private" and isinstance(m.get("text"),str):
                    result.append({"update_id":u["update_id"],"chat_id":self.chat,"text":m["text"][:4096]})
            return {"ok":True,"updates":result,"next_offset":max((x["update_id"] for x in updates),default=p["offset"]-1)+1}
        except ApiFailure as e: return failure(e)
    def send(self,p,ctx):
        if not self.allow_send or p.get("confirm_send") is not True or p["chat_id"] != self.chat:
            return {"ok":False,"code":"send_not_authorized"}
        if not p["text"].strip(): return {"ok":False,"code":"empty_message"}
        d=hashlib.sha256(json.dumps([p["chat_id"],p["text"]],ensure_ascii=False).encode()).hexdigest()
        key=p["idempotency_key"]
        with closing(sqlite3.connect(self.ledger)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT digest,state,message_id FROM outbound WHERE id=?",(key,)).fetchone()
            if row:
                if row[0]!=d:return {"ok":False,"code":"idempotency_conflict"}
                if row[1]=="sent":return {"ok":True,"message_id":row[2],"replayed":True}
                return {"ok":False,"code":"already_attempted_manual_review"}
            db.execute("INSERT INTO outbound VALUES(?,?,?,NULL)",(key,d,"pending"));db.commit()
        try:
            r=self.call("sendMessage",{"chat_id":self.chat,"text":p["text"]},ctx)
            mid=r["message_id"]
        except ApiFailure as e:
            with closing(sqlite3.connect(self.ledger)) as db, db:
                db.execute("UPDATE outbound SET state=? WHERE id=?",("uncertain" if e.status==0 else "rejected",key))
            return failure(e)
        with closing(sqlite3.connect(self.ledger)) as db, db:
            db.execute("UPDATE outbound SET state='sent',message_id=? WHERE id=?",(mid,key))
        return {"ok":True,"message_id":mid,"replayed":False}
    def operations(self):
        boolean={"type":"boolean"}
        def op(method, fn, fields, mutates=False):
            return Operation("telegram.bot."+method.lower(),method,object_schema(fields),fn,mutates,
                             "Official Telegram Bot API; opt-in scoped connector")
        return [op("getMe",self.me,{}),op("getWebhookInfo",self.webhook,{}),
                op("getUpdates",self.poll,{"offset":{"type":"integer","minimum":0,"maximum":2**52},
                     "timeout":{"type":"integer","minimum":1,"maximum":15},"confirm_polling":boolean,"confirm_ack":boolean},True),
                op("sendMessage",self.send,{"chat_id":{"type":"integer","minimum":-(2**52),"maximum":2**52},
                     "text":{"type":"string","minLength":1,"maxLength":4096},
                     "idempotency_key":{"type":"string","minLength":8,"maxLength":128,"pattern":"[A-Za-z0-9_.:-]+"},"confirm_send":boolean},True)]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,default=0)
    p.add_argument("--ledger",required=True)
    p.add_argument("--allow-poll",action="store_true")
    p.add_argument("--allow-send",action="store_true")
    args=p.parse_args()
    connector=TelegramConnector(TelegramTransport(os.environ.get("TELEGRAM_BOT_TOKEN")),
                                int(os.environ["TELEGRAM_ALLOWED_CHAT_ID"]),args.ledger,
                                allow_send=args.allow_send,allow_poll=args.allow_poll)
    ops=connector.operations()
    scope=[o.id for o in ops if not o.mutates or (args.allow_poll and o.id.endswith("getupdates")) or (args.allow_send and o.id.endswith("sendmessage"))]
    with LocalServer(port=args.port,operations=ops,scope=scope) as app:
        print("New API local: http://127.0.0.1:"+str(app.server_port),flush=True)
        # Existing owner-only bearer is delivered by the local console, never Telegram bot token.
        print("Bearer temporario da sessao local: "+app.token,flush=True)
        try:app.serve_forever()
        except KeyboardInterrupt: pass
if __name__=="__main__": main()
