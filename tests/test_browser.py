"""Native Chromium integration, mandatory in final qualification."""
import os,threading,time
from pathlib import Path
import pytest
from aethermesh import DomainSpec,generate,Mesh,refine
from aethermesh.bundles import replay
from aethermesh.workbench import create_server
def test_native_browser(tmp_path):
    try:from playwright.sync_api import sync_playwright,expect
    except ImportError:
        if os.environ.get("AETHER_REQUIRE_BROWSER")=="1":pytest.fail("Playwright required")
        pytest.skip("optional scoped browser")
    server=create_server(tmp_path/"project",port=0)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base="http://127.0.0.1:"+str(server.server_address[1]);outside=[]
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,args=["--disable-gpu"])
            page=browser.new_page(viewport={"width":1280,"height":720},accept_downloads=True)
            def route(r):
                if r.request.url.startswith(base+"/"):r.continue_()
                else:outside.append(r.request.url);r.abort()
            page.route("**/*",route)
            page.goto(base)
            expect(page.locator("#status")).to_have_text("Ready",timeout=30000)
            def run(button,expected="completed",hash_value=None):
                with page.expect_response(lambda r:r.url==base+"/api/jobs" and r.request.method=="POST") as response:
                    page.locator(button).click()
                assert response.value.status==202
                jid=response.value.json()["id"]
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    job=page.request.get(base+"/api/job?id="+jid).json()
                    if job["state"] not in ("queued","running"):break
                    time.sleep(.025)
                assert job["state"]==expected,job
                if hash_value:expect(page.locator("#hash")).to_contain_text(hash_value,timeout=30000)
                expect(page.locator("#cancel")).to_be_disabled(timeout=30000)
                expect(page.locator("#status")).to_have_text(expected,timeout=30000)
                return job
            m=generate(DomainSpec.rectangle(2,1,12,6))
            page.locator("#gallery").select_option("rectangle-tri");run("#run-gallery",hash_value=m.digest)
            initial=server.project.head
            page.locator("#groups").select_option("left");page.locator("#color").select_option("group")
            page.locator("#groups").select_option("")
            with page.expect_download() as download:page.locator("a[href='/api/download']").click()
            target=tmp_path/"mesh.mesh";download.value.save_as(target);assert Mesh.decode(target.read_bytes()).digest==m.digest
            page.locator("#import-file").set_input_files(str(target));run("#import",hash_value=m.digest)
            page.locator("#operation").select_option("validate");run("#execute")
            page.locator("#operation").select_option("refine");page.locator("#parameters").fill('{"strategy":"marked","marked":[]}')
            # Pick a rendered cell, using its stable ID rather than assuming a screen coordinate maps to cell 0.
            box=page.locator("#mesh").bounding_box()
            page.locator("#mesh").click(position={"x":box["width"]*.48,"y":box["height"]*.48})
            expect(page.locator("#selection")).to_contain_text("Cell ")
            import json
            marked=[int(i) for i in json.loads(page.locator("#parameters").input_value())["marked"]];assert len(marked)==1
            r=refine(m,strategy="marked",marked=marked)
            run("#execute",hash_value=r.mesh.digest)
            # Exact ancestry and picked stable ID, not only a completion badge.
            assert marked[0] in set(map(int,m.cell_ids))
            page.locator("#operation").select_option("repair_preview");run("#execute",hash_value=r.mesh.digest)
            expect(page.locator("#operation")).to_have_value("repair")
            # Decline preview: no mutation occurs until explicit apply.
            assert server.project.load().digest==r.mesh.digest
            page.locator("#operation").select_option("quality");run("#execute")
            page.locator("#metadata").click();expect(page.locator("#operation")).to_have_value("metadata")
            page.locator("#operation").select_option("quality")
            with page.expect_download() as download:page.locator("a[href='/api/bundle']").click()
            target=tmp_path/"research.zip";download.value.save_as(target);outcome=replay(target);assert outcome["matched"],outcome
            with page.expect_download() as download:page.locator("a[href='/api/report']").click()
            target=tmp_path/"report.html";download.value.save_as(target);assert "data:image/png;base64" in target.read_text(encoding="utf-8")
            out=Path(os.environ.get("AETHER_EVIDENCE_DIR",str(tmp_path)));out.mkdir(parents=True,exist_ok=True)
            for w,h in ((1280,720),(1920,1080)):
                page.set_viewport_size({"width":w,"height":h});page.screenshot(path=str(out/f"workbench-{w}.png"),full_page=True)
            page.locator("#operation").select_option("generate");page.locator("#parameters").fill('{"kind":"rectangle","parameters":{"width":1,"height":1,"nx":0,"ny":1}}')
            run("#execute",expected="failed",hash_value=r.mesh.digest)
            expect(page.locator("#result")).to_contain_text("invalid_input")
            page.locator("#history").select_option(initial);page.locator("#undo").click()
            expect(page.locator("#hash")).to_contain_text(m.digest,timeout=30000)
            assert not outside
            browser.close()
    finally:server.shutdown();server.server_close();server.jobs.close();thread.join(timeout=5)
