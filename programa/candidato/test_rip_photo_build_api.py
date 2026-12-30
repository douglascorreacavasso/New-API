import unittest,tempfile,struct,zlib,json,time,threading,os
from pathlib import Path
from rip_photo_build_api import *
def png(w,h,rgb):
    def chunk(t,b):return struct.pack(">I",len(b))+t+b+struct.pack(">I",zlib.crc32(t+b)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress((b"\x00"+bytes(rgb)*w)*h))+chunk(b"IEND",b"")
def workspace(path):
    path.mkdir()
    (path/ASSETS[0]).write_bytes(png(480,280,(20,40,61)))
    (path/ASSETS[1]).write_bytes(png(256,256,(30,180,160)))
    return {n:sha((path/n).read_bytes()) for n in ASSETS}
BOXES=[{"rect":[20,20,180,60],"text":"Ver arquivos","action":"Apenas prototipo visual"}]
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.work=self.root/"build";self.hashes=workspace(self.work)
        self.guard=self.root/"status.json"
        self.status={"schema":"bim-motriz-supervisor/1","enabled":True,"updated":time.time(),"resources":{"cpu_pct":5,"ram_gib":8,"e_free_gib":40}}
        self.guard.write_text(json.dumps(self.status))
    def tearDown(self):self.tmp.cleanup()
    def grant(self,approved=True,boxes=BOXES):return BuildGrant(self.work,self.hashes,boxes,self.guard,approved=approved)
    def test_missing_approval(self):
        with self.assertRaises(PermissionError):self.grant(False)
    def test_resource_guard(self):
        self.status["resources"]["cpu_pct"]=99;self.guard.write_text(json.dumps(self.status))
        with self.assertRaises(PermissionError):self.grant()
    def test_asset_pin(self):
        (self.work/ASSETS[0]).write_bytes(png(480,280,(20,40,62)))
        with self.assertRaises(PermissionError):self.grant()
    def test_existing_output(self):
        (self.work/"visual-rip-build").mkdir()
        with self.assertRaises(PermissionError):self.grant()
    def test_box_outside_canvas(self):
        with self.assertRaises(ValueError):self.grant(boxes=[{"rect":[400,200,200,200],"text":"a","action":"b"}])
    def test_extra_workspace_file(self):
        (self.work/"other.txt").write_text("never read")
        with self.assertRaises(PermissionError):self.grant()
    def test_cancel_and_layout(self):
        g=self.grant();native=NativeBuild.installed(g)
        ctx=type("Ctx",(),{"cancel":threading.Event()})();ctx.cancel.set()
        p={"request_id":"megavisi-phase1","layout_id":"megavisi-ui-v1","lang":"CS","boxes":BOXES,"asset_id":"synthetic-assets-v1"}
        with self.assertRaises(ValueError):native.run(p,ctx)
        self.assertFalse(g.output.exists());ctx.cancel.clear()
        with self.assertRaises(PermissionError):native.run({**p,"boxes":[{"rect":[1,2,3,4],"text":"a","action":"b"}]},ctx)
        self.assertFalse(g.output.exists())
    @unittest.skipUnless("TEST_NATIVE_RIP_BUILD_GUARD" in os.environ,"opt-in: one true isolated compile")
    def test_native_build_opt_in(self):
        g=BuildGrant(self.work,self.hashes,BOXES,Path(os.environ["TEST_NATIVE_RIP_BUILD_GUARD"]),approved=True)
        r=photo_build(g)
        self.assertTrue(r["compiled"]);self.assertFalse(r["executed"]);self.assertFalse(r["general_development_complete"])
        self.assertEqual(set(r["artifacts"]),OUTPUTS)
        with self.assertRaises(PermissionError):g.verify()
if __name__=="__main__":unittest.main()
