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
            regions=call("ota","ui.detect",{"image_png":png(p)},token)
            assert regions["schema"]=="ota.ui-regions.v1"
            assert call("ota","ui.relations",{"report":regions},token)["schema"]=="ota.ui-relations.v1"
            assert call("ocrota","optical.compare",{"reference_png":png(p),"observed_png":png(p),"protocol":"known_background_change"},token)["schema"]=="ocrota.optical-evidence.v1"
            assert "global_quality" in call("votra","optical.quality",{"image_png":png(p)},token)
            assert call("ota","visual.compare",{"reference_png":png(p),"candidate_png":png(p)},token)["changed_fraction"]==0
        assert call("ocrota","ocr.structure",{"words":[{"box":[1,1,20,15],"text":"teste"}],"size_px":[100,100]},token)["schema"]=="ocrota.ocr-structure.v1"
        assert call("ocrota","coverage.angular",{"centers":[[1,0,0],[0,1,0],[-1,0,0]],"object_center":[0,0,0],"up_axis":[0,0,1]},token)["schema"]=="ocrota.colmap-angular-coverage.v1"
        first={"sensor_id":"A","clock_domain":"fixture","coordinate_frame":"fixture","target_candidate":"fixture","metric_calibrated":True,"position_m":[0,0,2],"covariance_m2":[[.01,0,0],[0,.01,0],[0,0,.01]],"timestamp_s":1.,"timestamp_uncertainty_s":.001}
        second={**first,"sensor_id":"B"}
        assert call("votra","sensor.fuse",{"first":first,"second":second},token)["status"]=="conditional_fusion_candidate"
        a=call("votra","articulation.measure",{"points":[[1,0],[0,0],[0,1]],"joints":{"hinge":[0,1,2]}},token)
        assert abs(a["angles_deg"]["hinge"]-90)<1e-8
        try:call("ota","capabilities",{},"z"*40)
        except PerceptionUnavailable:pass
        else:raise AssertionError("Wrong token accepted")
        print("PASS: three native services, nine operations, wrong-token rejection")
    finally:
        for p in processes:p.terminate()
        for p in processes:
            try:p.wait(5)
            except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=="__main__":main()
