"""Native Chromium integration, mandatory in final qualification."""
import os,threading,hashlib
from pathlib import Path
import pytest
from aethermesh import DomainSpec,generate,Mesh
from aethermesh.workbench import create_server
def test_native_browser(tmp_path):
    try:from playwright.sync_api import sync_playwright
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
            page.goto(base);page.locator("#status").wait_for()
            page.wait_for_function("document.querySelector('#status').textContent==='Ready'")
            page.locator("#gallery").select_option("rectangle-tri");page.locator("#run-gallery").click()
            page.wait_for_function("document.querySelector('#status').textContent==='completed'",timeout=30000)
            m=generate(DomainSpec.rectangle(2,1,12,6));assert m.digest in page.locator("#hash").inner_text()
            page.locator("#groups").select_option("left");page.locator("#color").select_option("group")
            page.locator("#groups").select_option("")
            with page.expect_download() as download:page.locator("a[href='/api/download']").click()
            target=tmp_path/"mesh.mesh";download.value.save_as(target);assert Mesh.decode(target.read_bytes()).digest==m.digest
            page.locator("#import-file").set_input_files(str(target));page.locator("#import").click()
            page.wait_for_function("document.querySelector('#status').textContent==='completed'",timeout=30000)
            page.locator("#operation").select_option("validate");page.locator("#execute").click()
            page.wait_for_function("document.querySelector('#status').textContent==='completed'",timeout=30000)
            page.locator("#operation").select_option("refine");page.locator("#parameters").fill('{"strategy":"marked","marked":[0]}');page.locator("#execute").click()
            page.wait_for_function("document.querySelector('#status').textContent==='completed'",timeout=30000)
            assert m.digest not in page.locator("#hash").inner_text()
            page.locator("#operation").select_option("quality");page.locator("#execute").click()
            page.wait_for_function("document.querySelector('#status').textContent==='completed'",timeout=30000)
            out=Path(os.environ.get("AETHER_EVIDENCE_DIR",str(tmp_path)));out.mkdir(parents=True,exist_ok=True)
            for w,h in ((1280,720),(1920,1080)):
                page.set_viewport_size({"width":w,"height":h});page.screenshot(path=str(out/f"workbench-{w}.png"),full_page=True)
            assert not outside
            browser.close()
    finally:server.shutdown();server.server_close();thread.join(timeout=5)
