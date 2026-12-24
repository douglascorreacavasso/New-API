import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from server import LocalServer, encode, decode, Context
from telegram_connector import TelegramConnector, ApiFailure

class MockBot:
    def __init__(self):
        self.calls=[];self.webhook=False;self.error=[];self.sent=0
    def __call__(self,method,payload):
        self.calls.append((method,payload))
        if self.error:
            e=self.error.pop(0)
            if e:raise e
        if method=="getMe":return {"id":777,"username":"fixture_bot","is_bot":True}
        if method=="getWebhookInfo":return {"url":"https://fixture.invalid/test" if self.webhook else "","pending_update_count":0}
        if method=="getUpdates":return [
            {"update_id":99,"message":{"chat":{"id":101,"type":"private"},"text":"Curitiba,PR,BR"}},
            {"update_id":100,"message":{"chat":{"id":202,"type":"private"},"text":"DO_NOT_SHARE"}},
        ]
        if method=="sendMessage":
            self.sent+=1;return {"message_id":1000+self.sent}
        raise AssertionError("unknown method")

class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"ledger.sqlite"
        self.bot=MockBot()
        self.connector=TelegramConnector(self.bot,101,self.path,allow_send=True,allow_poll=True)
        ops=self.connector.operations()
        self.api=LocalServer(operations=ops,scope={o.id for o in ops})
        self.thread=threading.Thread(target=self.api.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.api.shutdown();self.thread.join(3);self.api.server_close();self.tmp.cleanup()
    def request(self,method,path,status,body=None,auth=True):
        h={"Authorization":"Bearer "+self.api.token} if auth else {}
        if body is not None:h["Content-Type"]="application/json"
        c=HTTPConnection("127.0.0.1",self.api.server_port,timeout=4)
        try:
            c.request(method,path,None if body is None else encode(body),h)
            r=c.getresponse();d=decode(r.read());self.assertEqual(r.status,status);return d
        finally:c.close()
    def job(self,method,p):
        j=self.request("POST","/api/jobs",202,{"operation":"telegram.bot."+method,"input":p})
        for _ in range(100):
            r=self.request("GET","/api/jobs/"+j["id"],200)
            if r["status"] not in {"queued","running"}:
                self.assertEqual(r["status"],"completed");return r["result"]
            time.sleep(.02)
        self.fail("job timeout")
    def test_contract_auth_and_getme(self):
        self.request("GET","/api/capabilities",401,auth=False)
        caps=self.request("GET","/api/capabilities",200)["operations"]
        self.assertEqual(len(caps),4)
        self.assertIn("/api/jobs",self.request("GET","/openapi.json",200)["paths"])
        self.assertEqual(self.job("getme",{})["username"],"fixture_bot")
        self.assertFalse(self.job("getwebhookinfo",{})["webhook_configured"])
    def test_workflow_poll_and_send(self):
        # Workflow client does not see other chat text; transport is mocked.
        p={"offset":0,"timeout":1,"confirm_polling":True,"confirm_ack":False}
        r=self.job("getupdates",p)
        self.assertEqual(r["updates"],[{"update_id":99,"chat_id":101,"text":"Curitiba,PR,BR"}])
        self.assertEqual(r["next_offset"],101)
        s={"chat_id":101,"text":"Temperatura de teste simulada","idempotency_key":"update:99","confirm_send":True}
        first=self.job("sendmessage",s)
        second=self.job("sendmessage",s)
        self.assertEqual(first["message_id"],second["message_id"]);self.assertTrue(second["replayed"])
        self.assertEqual(self.bot.sent,1)
        renewed=TelegramConnector(self.bot,101,self.path,allow_send=True)
        self.assertTrue(renewed.send(s,Context())["replayed"])
        self.assertEqual(self.bot.sent,1)
    def test_webhook_conflict_and_consent(self):
        p={"offset":0,"timeout":1,"confirm_polling":True,"confirm_ack":False}
        self.bot.webhook=True;self.assertEqual(self.job("getupdates",p)["code"],"webhook_active")
        self.assertNotIn("getUpdates",[x[0] for x in self.bot.calls])
        self.bot.webhook=False;p.update(offset=101)
        self.assertEqual(self.job("getupdates",p)["code"],"offset_ack_required")
        s={"chat_id":202,"text":"no","idempotency_key":"update:100","confirm_send":True}
        self.assertEqual(self.job("sendmessage",s)["code"],"send_not_authorized")
        s.update(chat_id=101,confirm_send=False)
        self.assertEqual(self.job("sendmessage",s)["code"],"send_not_authorized")
        self.assertEqual(self.bot.sent,0)
    def test_401_403_429_and_transport_unknown(self):
        for status,label in [(401,"unauthorized"),(403,"forbidden")]:
            self.bot.error=[ApiFailure(status)]
            self.assertEqual(self.job("getme",{})["code"],label)
        self.bot.error=[ApiFailure(429,0)]
        self.assertTrue(self.job("getme",{})["ok"])
        self.bot.error=[ApiFailure(429,60)]
        self.assertEqual(self.job("getme",{})["retry_after"],60)
        s={"chat_id":101,"text":"simulated attempt","idempotency_key":"fixture:unknown","confirm_send":True}
        self.bot.error=[ApiFailure(0)]
        self.assertEqual(self.job("sendmessage",s)["code"],"transport_unknown")
        self.assertEqual(self.job("sendmessage",s)["code"],"already_attempted_manual_review")
        s["text"]="other";self.assertEqual(self.job("sendmessage",s)["code"],"idempotency_conflict")
        self.assertEqual(self.bot.sent,0)

if __name__=="__main__": unittest.main()
