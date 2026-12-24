import copy,json,re,sys,time,threading,unittest,urllib.request,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ccs_n8n_lifecycle as L
P=L.CLIMA; A="a"*64; B="b"*64; IMG="sha256:"+"c"*64
class Mock:
    def __init__(self,state=None):
        self.up=True;self.desktop="running";self.inst=True;self.validpaths=True;self.busy=False;self.healthy=False;self.images=[P.image];self.rows={};self.calls=[];self.fail=None
        if state:self.rows[A]=self.row(A,P.container,state);self.healthy=state=="running"
    def row(self,i,name,state,mounts=None):
        return [i,"/"+name,P.image,IMG,state,mounts if mounts is not None else [
          {"Destination":"/home/node/.n8n","Type":"bind","RW":True,"Source":P.data},{"Destination":"/workflow-clima.json","Type":"bind","RW":False,"Source":P.workflow}],{"5678/tcp":[{"HostIp":"127.0.0.1","HostPort":str(P.port)}]},False,"bridge","",None,[]]
    def installed(self):return self.inst
    def desktop_status(self):return self.desktop
    def engine(self):return self.up
    def containers(self):
        if self.fail=="ls":raise L.Blocked("docker_command_unconfirmed")
        return list(self.rows)
    def inspect(self,i):
        if self.fail=="inspect":raise L.Blocked("docker_command_unconfirmed")
        return copy.deepcopy(self.rows[i])
    def image_digests(self,i):return self.images
    def paths(self):return self.validpaths
    def occupied(self):return self.busy
    def health(self):return self.healthy
    def open_desktop(self):
        self.calls.append("open")
        self.desktop="starting"
    def create(self):
        self.calls.append("create");self.rows[A]=self.row(A,P.container,"created")
        if self.fail=="create":raise L.Blocked("command_unconfirmed")
        return A
    def start(self,i):
        self.calls.append(("start",i))
        if self.fail=="start":raise L.Blocked("command_unconfirmed")
        self.rows[i][4]="running";self.healthy=True

class Guards(unittest.TestCase):
    def probe(self,d,action,reason=None):
        r=L.preflight(d)
        self.assertEqual(action,r["next_action"],r)
        if reason:self.assertEqual(reason,r["reason"],r)
        self.assertEqual(r["digest"],L.digest({k:v for k,v in r.items() if k!="digest"}))
        return r
    def apply(self,d,action):return L.apply(d,self.probe(d,action)["digest"],True,action)
    def test_no_install(self):
        d=Mock();d.inst=False;self.probe(d,"blocked","install_not_detected")
    def test_engine_unavailable_is_not_absence(self):
        d=Mock();d.up=False;r=self.probe(d,"blocked","engine_unavailable_not_absence");self.assertFalse(r["absent_verified"]);self.assertFalse(r["inventory_confirmed"])
    def test_launch_only_stopped(self):
        d=Mock();d.up=False;d.desktop="stopped";r=self.apply(d,"open_desktop");self.assertEqual(d.calls,["open"]);self.assertEqual(r["status"],"check_required");self.assertFalse(r["readback"]["ready_for_telegram"])
    def test_no_restart_running_broken_engine(self):
        d=Mock();d.up=False;self.probe(d,"blocked","engine_unavailable_not_absence");self.assertFalse(d.calls)
    def test_sleeping_engine_not_absence(self):
        for value in ("resource_saver","paused"):
            d=Mock();d.up=False;d.desktop=value;r=self.probe(d,"blocked","resource_saver_or_paused_engine_unconfirmed");self.assertFalse(r["absent_verified"]);self.assertFalse(d.calls)
    def test_status_unknown(self):
        d=Mock();d.up=False;d.desktop="unknown";self.probe(d,"blocked")
    def test_error_ls_not_absence(self):
        d=Mock();d.fail="ls";self.assertFalse(self.probe(d,"blocked")["absent_verified"])
    def test_error_inspect_not_absence(self):
        d=Mock("exited");d.fail="inspect";self.assertFalse(self.probe(d,"blocked")["absent_verified"])
    def test_valid_existing_start(self):
        d=Mock("exited");r=self.apply(d,"start_existing");self.assertEqual(r["status"],"healthy");self.assertEqual(d.calls,[("start",A)]);self.probe(d,"none","healthy")
    def test_running_noop(self):
        d=Mock("running");self.assertTrue(self.probe(d,"none")["healthy"]);self.assertFalse(d.calls)
    def test_running_unhealthy_no_restart(self):
        d=Mock("running");d.healthy=False;self.probe(d,"none","running_wait_health")
    def test_existing_created(self):
        d=Mock("created");self.probe(d,"start_existing")
    def test_start_port_conflict(self):
        d=Mock("created");d.busy=True;self.probe(d,"blocked","port_occupied")
    def test_paths_missing(self):
        d=Mock();d.validpaths=False;self.probe(d,"blocked","source_paths_unconfirmed")
    def test_create_pin_missing(self):
        d=Mock();d.images=[];r=self.probe(d,"blocked","image_not_verified_locally");self.assertTrue(r["absent_verified"])
    def test_create_port_conflict(self):
        d=Mock();d.busy=True;self.probe(d,"blocked","port_occupied")
    def test_existing_bad_image(self):
        d=Mock("exited");d.images=[];self.probe(d,"blocked","image_pin_mismatch")
    def test_existing_bad_mount(self):
        d=Mock("exited");d.rows[A][5][0]["Source"]="E:/Different";self.probe(d,"blocked","mounts_mismatch")
    def test_existing_bad_port(self):
        d=Mock("exited");d.rows[A][6]["5678/tcp"][0]["HostIp"]="0.0.0.0";self.probe(d,"blocked","port_mapping_mismatch")
    def test_existing_privileged(self):
        d=Mock("exited");d.rows[A][7]=True;self.probe(d,"blocked","container_policy_mismatch")
    def test_existing_host_network(self):
        d=Mock("exited");d.rows[A][8]="host";self.probe(d,"blocked","container_policy_mismatch")
    def test_existing_unexpected_state(self):
        d=Mock("paused");self.probe(d,"blocked","container_state_unsafe")
    def test_duplicate_mount_owner(self):
        d=Mock();d.rows[B]=d.row(B,"other","exited");self.probe(d,"blocked","mount_in_use_by_other")
    def test_parent_mount_owner(self):
        d=Mock();d.rows[B]=d.row(B,"other","exited",[{"Type":"bind","Source":"/run/desktop/mnt/host/e/POS_CHATBOT_CLIMA"}]);self.probe(d,"blocked","mount_in_use_by_other")
    def test_root_mount_owner(self):
        d=Mock();d.rows[B]=d.row(B,"other","exited",[{"Type":"bind","Source":"E:/"}]);self.probe(d,"blocked","mount_in_use_by_other")
    def test_malformed_inventory(self):
        d=Mock();d.rows["bad"]=[];self.assertFalse(self.probe(d,"blocked","inventory_invalid")["absent_verified"])
    def test_confirmed_absent_create_once(self):
        d=Mock();r=self.apply(d,"create_and_start");self.assertEqual(r["status"],"healthy");self.assertEqual(d.calls,["create",("start",A)]);self.probe(d,"none")
    def test_uncertain_create_does_not_retry(self):
        d=Mock();d.fail="create";r=self.apply(d,"create_and_start");self.assertEqual(r["status"],"partial_check_required");self.assertEqual(d.calls,["create"]);self.probe(d,"start_existing")
    def test_uncertain_start_does_not_retry(self):
        d=Mock("exited");d.fail="start";r=self.apply(d,"start_existing");self.assertEqual(r["status"],"partial_check_required");self.assertEqual(d.calls,[("start",A)])
    def test_stale_state_no_create(self):
        d=Mock();r=self.probe(d,"create_and_start");d.rows[A]=d.row(A,P.container,"created")
        with self.assertRaises(L.Blocked):L.apply(d,r["digest"],True,"create_and_start")
        self.assertFalse(d.calls)
    def test_missing_confirm(self):
        d=Mock();r=self.probe(d,"create_and_start")
        with self.assertRaises(L.Blocked):L.apply(d,r["digest"],False,"create_and_start")
        self.assertFalse(d.calls)
    def test_action_mismatch(self):
        d=Mock();r=self.probe(d,"create_and_start")
        with self.assertRaises(L.Blocked):L.apply(d,r["digest"],True,"start_existing")
        self.assertFalse(d.calls)
    def test_cancel_before_mutation(self):
        d=Mock();r=self.probe(d,"create_and_start")
        with self.assertRaises(L.Blocked):L.apply(d,r["digest"],True,"create_and_start",cancel=lambda:True)
        self.assertFalse(d.calls)
    def test_cancel_after_create(self):
        d=Mock();r=self.probe(d,"create_and_start");out=L.apply(d,r["digest"],True,"create_and_start",cancel=lambda:bool(d.calls));self.assertEqual(d.calls,["create"]);self.assertEqual(out["status"],"partial_check_required")
    def test_actual_driver_commands_in_memory(self):
        # No subprocess: capture exact generated CLI args.
        driver=L.DockerDesktop(P);calls=[]
        def call(args,timeout,desktop=False):
            calls.append((args,desktop))
            if args[0]=="desktop":return '{"Status":"stopped"}' if args[1]=="status" else ""
            return A
        driver._run=call
        self.assertEqual(driver.desktop_status(),"stopped");driver.open_desktop();driver.create();driver.start(A)
        self.assertEqual(calls[0],(("desktop","status","--format","json"),True))
        self.assertEqual(calls[1],(("desktop","start","--detach"),True))
        self.assertEqual(calls[3],(("start",A),False));argv=calls[2][0]
        self.assertEqual(argv[:3],("container","create","--pull=never"));self.assertIn("127.0.0.1:5679:5678",argv);self.assertIn(P.image,argv);self.assertIn("type=bind,src="+P.data+",dst=/home/node/.n8n",argv)
        self.assertNotIn("OPENWEATHER_API_KEY",str(argv));self.assertNotIn("token",str(argv).lower())
    def test_path_aliases(self):
        for v in ("E:/POS_CHATBOT_CLIMA/n8n-data",r"E:\POS_CHATBOT_CLIMA\n8n-data","/host_mnt/e/POS_CHATBOT_CLIMA/n8n-data","/run/desktop/mnt/host/e/POS_CHATBOT_CLIMA/n8n-data"):
            self.assertEqual(L.normalized_path(v),L.normalized_path(P.data))
    def test_no_credentials_or_external_ready(self):
        d=Mock("running");r=self.probe(d,"none");self.assertFalse(r["ready_for_telegram"]);self.assertNotIn("credentials",json.dumps(r))
    def test_new_api_http(self):
        import server as api
        d=Mock("exited")
        def invoke(op,payload,unauthorized=False,extra=None):
            s=L.session(api,d,op);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
            base=f"http://127.0.0.1:{s.server_port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def req(route,body=None,auth=True):
                headers={"Content-Type":"application/json"}
                if auth:headers["Authorization"]="Bearer "+s.token
                q=urllib.request.Request(base+route,data=None if body is None else json.dumps(body).encode(),headers=headers)
                with opener.open(q,timeout=4) as r:return json.load(r)
            try:
                cap=req("/api/capabilities")["operations"];self.assertEqual([c["id"] for c in cap],[op]);self.assertEqual(cap[0]["mutates"],op==L.APPLY)
                if unauthorized:
                    with self.assertRaises(urllib.error.HTTPError) as e:req("/api/jobs",{"operation":op,"input":payload},False)
                    self.assertEqual(e.exception.code,401);return
                if extra:
                    with self.assertRaises(urllib.error.HTTPError):req("/api/jobs",{"operation":op,"input":{**payload,**extra}})
                    return
                j=req("/api/jobs",{"operation":op,"input":payload})
                for _ in range(100):
                    r=req("/api/jobs/"+j["id"])
                    if r["status"] not in ("queued","running"):break
                    time.sleep(.01)
                self.assertEqual(r["status"],"completed",r);return r["result"]
            finally:s.shutdown();s.server_close();t.join(3)
        invoke(L.PROBE,{},True);invoke(L.PROBE,{},extra={"host":"remote"});r=invoke(L.PROBE,{})
        body={"confirmed":True,"digest":r["digest"],"action":"start_existing"};invoke(L.APPLY,body,extra={"command":"docker rm"});self.assertFalse(d.calls)
        out=invoke(L.APPLY,body);self.assertEqual(out["status"],"healthy");self.assertEqual(d.calls,[("start",A)])
if __name__=="__main__":unittest.main(verbosity=2)
