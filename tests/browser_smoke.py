"""Exercise the built tool at a project subpath with desktop and narrow screens."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    out = ROOT / "browser-checks"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "sunshineledger")
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=temporary)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                    page=browser.new_page(viewport={"width":1100,"height":850})
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/sunshineledger/")
                    expect(page.locator("#rows tr").first).to_contain_text("Registered Nurse")
                    page.screenshot(path=str(out / "desktop.png"))
                    page.set_viewport_size({"width":390,"height":844})
                    page.select_option("#province","BC")
                    expect(page.locator("#context")).to_contain_text("March 31")
                    expect(page.locator("#kind option")).to_have_count(1)
                    page.fill("#query","child protection")
                    expect(page.locator("#rows tr").first).to_contain_text("Child Protection Worker")
                    page.select_option("#edition",index=1)
                    expect(page.locator("#rows tr").first).to_contain_text("Child Protection Worker")
                    page.fill("#query","nobody-with-this-title")
                    expect(page.locator("#status")).to_contain_text("No matching group")
                    page.select_option("#province","ON")
                    page.select_option("#kind","employers")
                    page.fill("#query","city of toronto")
                    expect(page.locator("#rows tr").first).to_contain_text("Toronto")
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    page.screenshot(path=str(out / "mobile.png"))
                    page.get_by_role("link",name="City of Toronto pay on Ontario’s Sunshine List").click()
                    expect(page.locator("h1")).to_contain_text("City of Toronto pay")
                    page.get_by_role("link",name="Explore related groups in the salary search").click()
                    expect(page.locator("#rows tr").first).to_contain_text("Toronto")
                    expect(page.locator("#kind")).to_have_value("employers")
                    page.get_by_role('link',name='Alberta prosecutors').click()
                    expect(page.locator('#context')).to_contain_text('base salary')
                    page.select_option('#edition','2025')
                    expect(page.locator('#rows .trend').first.locator('circle').nth(6)).to_be_attached()
                    page.select_option('#metric','count')
                    page.locator('#rows summary').first.click()
                    expect(page.locator('#rows details[open]')).to_contain_text('277 rows')
                    page.get_by_role('link',name='Link to this history',exact=True).click()
                    expect(page.locator('#rows details[open]')).to_contain_text('203,462')
                    expect(page.locator('#metric')).to_have_value('count')
                    page.get_by_role('link',name='Manitoba teachers').click()
                    expect(page.locator('#rows tr').first).to_contain_text('Teacher')
                    page.select_option('#kind','fiscal_titles')
                    expect(page.locator('#context')).to_contain_text('fiscal reports')
                    expect(page.locator('#rows tr').first).to_contain_text('Correctional Off 1')
                    page.locator('#rows summary').first.click()
                    page.locator('#history-note').evaluate('(e)=>e.scrollIntoView()')
                    page.screenshot(path=str(out / 'history.png'))
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    assert not errors,errors
                    browser.close()
            finally:
                server.shutdown()


if __name__=="__main__":
    main()
