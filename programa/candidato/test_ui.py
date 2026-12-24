"""Proof through the actual New API launcher (isolated loopback, real Chromium)."""
import argparse
from pathlib import Path
import subprocess
import sys
import json


def main():
    from playwright.sync_api import expect, sync_playwright
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--browser",required=True,type=Path)
    ap.add_argument("--evidence",required=True,type=Path)
    args=ap.parse_args()
    args.evidence.mkdir(parents=True,exist_ok=True)
    executable=Path(__file__).with_name("server.py")
    server=subprocess.Popen([sys.executable,"-B",str(executable),"--port","0"],
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
    try:
        base=server.stdout.readline().strip().split()[-1].rstrip('/')
        token=server.stdout.readline().strip().split()[-1]
        assert base.startswith("http://127.0.0.1:") and len(token)>=20
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=str(args.browser),args=["--no-sandbox"])
            p=browser.new_page(viewport={"width":1366,"height":950},accept_downloads=True)
            blocked=[];errors=[]
            p.on("pageerror",lambda e:errors.append(str(e)))
            def only_local(route):
                if route.request.url.startswith(base + "/") or route.request.url.startswith("blob:"): route.continue_()
                else: blocked.append(route.request.url.split(":")[0]);route.abort()
            p.route("**/*",only_local)
            p.on("dialog",lambda d:d.accept())
            p.goto(base+"/")
            def open_screen(key):
                p.locator('nav a[href="#'+key+'"]').click()
                expect(p.locator('nav a[href="#'+key+'"]')).to_have_attribute("aria-current","page")
            open_screen("acesso")
            p.locator("#token").fill("invalid")
            p.locator("#connect").click()
            expect(p.locator("#notice")).to_have_attribute("data-error","true")
            p.locator("#token").fill(token)
            p.locator("#connect").click()
            expect(p.locator("#connection")).to_contain_text("autenticada")
            assert all(token not in str(p.evaluate(x)) for x in ["JSON.stringify(localStorage)","JSON.stringify(sessionStorage)","document.body.innerText"])
            open_screen("inicio")
            p.screenshot(path=args.evidence/"01-inicio.png",full_page=True)
            open_screen("simulador")
            assert "fixture.document.rename" not in p.locator("#operation").inner_text()
            p.locator("#operation").select_option("fixture.document.read")
            p.locator("#send-job").click()
            expect(p.locator("#job-state")).to_have_text("Concluído",timeout=10000)
            baseline=json.loads(p.locator("#job-result").inner_text())
            open_screen("fontes")
            p.locator("#operation").select_option("fixture.document.rename")
            p.locator("#job-input").fill('{"title":"Bancada UI"}')
            p.locator("#send-job").click()
            expect(p.locator("#job-state")).to_have_text("Concluído",timeout=10000)
            expect(p.locator("#job-result")).to_contain_text("Bancada UI")
            p.screenshot(path=args.evidence/"02-trabalho.png",full_page=True)
            p.locator("#rollback-job").click()
            expect(p.locator("#job-state")).to_have_text("Revertido")
            open_screen("simulador")
            p.locator("#operation").select_option("fixture.document.read")
            p.locator("#send-job").click()
            expect(p.locator("#job-state")).to_have_text("Concluído",timeout=10000)
            restore=json.loads(p.locator("#job-result").inner_text())
            assert restore["title"]==baseline["title"]
            open_screen("fontes");p.locator("#operation").select_option("fixture.check.batch")
            p.locator("#job-input").fill('{"steps":80}')
            p.locator("#send-job").click();expect(p.locator("#cancel-job")).to_be_enabled()
            p.locator("#cancel-job").click();expect(p.locator("#job-state")).to_have_text("Cancelado",timeout=10000)
            open_screen("contrato");p.locator("#load-contract").click()
            expect(p.locator("#contract-json")).to_contain_text('/api/jobs')
            with p.expect_download() as downloaded:p.locator("#export-contract").click()
            assert downloaded.value.suggested_filename=="new-api-openapi.json"
            open_screen("monitor");p.locator("#monitor-events").click()
            expect(p.locator("#workspace")).to_contain_text("fixture.check.batch")
            p.screenshot(path=args.evidence/"03-monitor.png",full_page=True)
            open_screen("grafo");expect(p.locator("#workspace")).to_contain_text("fixture.document.rename")
            open_screen("entrega")
            shipment=json.loads(p.locator("#delivery-json").inner_text())
            assert len(shipment["jobs"])==4 and token not in json.dumps(shipment)
            all_keys=[a.lstrip("#") for a in p.locator("nav a").evaluate_all("(nodes)=>nodes.map(n=>n.getAttribute('href'))")]
            assert len(all_keys)==17
            for key in all_keys:open_screen(key)
            mobile=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
            mobile.goto(base);mobile.locator("#menu").click();mobile.locator('nav a[href="#ajuda"]').click()
            assert mobile.locator("html").evaluate("(el)=>el.scrollWidth")<=390
            mobile.screenshot(path=args.evidence/"04-mobile.png",full_page=True)
            assert not errors and not blocked,(errors,blocked)
            receipt={"chromium":browser.version,"pages_navigated":len(all_keys),"auth":"reject_then_connect","jobs":"read/rename/rollback/read/cancel","contract_download":True,"mobile_px":390,"page_errors":0,"external_requests":0}
            (args.evidence/"ui-browser.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
            print(receipt)
    finally:
        server.terminate()
        try:server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)


if __name__=="__main__":main()
