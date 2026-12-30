import unittest,threading
from rip_photo_api import *
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.native=NativeSource.installed()
    def test_native_source(self):
        boxes=[{"rect":[10,20,100,40],"text":"Abrir","action":"Visual apenas"},
               {"rect":[10,70,100,40],"text":"Revisar","action":"Sem excluir"}]
        r=photo_source(boxes,self.native)
        self.assertTrue(r["visual_only"]);self.assertFalse(r["compiled"])
        self.assertEqual(r["source"].count("MessageBox.Show("),2)
        self.assertEqual(r["newapi_receipt"]["state"],"completed")
        self.assertEqual(r["source_sha256"],sha(r["source"].encode()))
    def test_invalid_rect(self):
        for r in ([1,2,3],[-1,2,3,4],[0,0,0,1],[4096,2,3,4],[True,1,2,3]):
            with self.assertRaises(ValueError):validate_boxes([{"rect":r,"text":"a","action":"b"}])
    def test_no_edited_code(self):
        for b in ({"rect":[1,2,3,4],"text":"a","action":"b","edited":"anything"},
                  {"rect":[1,2,3,4],"text":"a","action":"quote \" not allowed"},
                  {"rect":[1,2,3,4],"text":"a\nb","action":"b"}):
            with self.assertRaises(ValueError):validate_boxes([b])
    def test_cancel(self):
        c=type("Ctx",(),{"cancel":threading.Event()})();c.cancel.set()
        with self.assertRaises(ValueError):self.native.run({"request_id":"megavisi-phase1","layout_id":"megavisi-ui-v1","lang":"CS","boxes":[{"rect":[1,2,3,4],"text":"a","action":"b"}]},c)
    def test_scope(self):
        c=type("Ctx",(),{"cancel":threading.Event()})()
        with self.assertRaises(PermissionError):self.native.run({"request_id":"other","layout_id":"megavisi-ui-v1","lang":"CS","boxes":[]},c)
if __name__=="__main__":unittest.main()
