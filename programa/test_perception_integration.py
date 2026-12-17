"""Integration against pinned real engines; no mocks."""
import os,sys,subprocess,time,secrets,tempfile
from pathlib import Path
from PIL import Image
from perception_client import call,png,PerceptionUnavailable
PINS={"ota":[18741,"ota.perception_sdk"],"ocrota":[18742,"perception_sdk"],"votra":[18743,"votra.perception_sdk"]}
def main():
    root=Path(os.environ["PERCEPTION_FIXTURES"]).resolve();token=secrets.token_urlsafe(32);processes=[]
    try:
        for engine,(port,module) in PINS.items():
            cwd=root/engine
            env={**os.environ,"PERCEPTION_API_TOKEN":token,"PYTHONPATH":str(cwd/"programa/motores" if engine=="ocrota" else cwd)}
            processes.append(subprocess.Popen([sys.executable,"-m",module,"--port",str(port)],cwd=cwd,env=env))
        for engine in PINS:
            for i in range(40):
                try:
                    caps=call(engine,"capabilities",{},token,timeout=2);assert len(caps["operations"])==3;break
                except PerceptionUnavailable:time.sleep(.25)
            else:raise RuntimeError(engine+" failed startup")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.png";Image.new("RGB",(64,64),(100,100,100)).save(p)
            assert call("ota","ui.detect",{"image_png":png(p)},token)["schema"]=="ota.ui-regions.v1"
            assert call("ota","visual.compare",{"reference_png":png(p),"candidate_png":png(p)},token)["changed_fraction"]==0
        assert call("ocrota","ocr.structure",{"words":[{"box":[1,1,20,15],"text":"teste"}],"size_px":[100,100]},token)["schema"]=="ocrota.ocr-structure.v1"
        a=call("votra","articulation.measure",{"points":[[1,0],[0,0],[0,1]],"joints":{"hinge":[0,1,2]}},token)
        assert abs(a["angles_deg"]["hinge"]-90)<1e-8
        try:call("ota","capabilities",{},"z"*40)
        except PerceptionUnavailable:pass
        else:raise AssertionError("Wrong token accepted")
        print("PASS: three native services, four operations, wrong-token rejection")
    finally:
        for p in processes:p.terminate()
        for p in processes:
            try:p.wait(5)
            except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=="__main__":main()
