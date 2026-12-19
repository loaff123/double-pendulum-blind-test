"""Browser regression at a project subpath or on the signed-out GitHub Pages site."""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SLUG = "double-pendulum-blind-test"
REPO = f"https://github.com/loaff123/{SLUG}"
LIVE = f"https://loaff123.github.io/{SLUG}/"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def local():
    with tempfile.TemporaryDirectory(dir=ROOT/"work") as temp:
        shutil.copytree(ROOT/"docs", Path(temp)/SLUG)
        handler = partial(Quiet,directory=temp)
        with ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}/{SLUG}/"
            finally:
                server.shutdown()
                thread.join()


def check(browser, url, width, height, out, links):
    mobile = width == 390
    ctx = browser.new_context(viewport=dict(width=width,height=height),
                              is_mobile=mobile,has_touch=mobile,device_scale_factor=1)
    assert not ctx.cookies()
    page = ctx.new_page()
    page.set_default_timeout(20000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
    page.on("response",lambda r: errors.append((r.status,r.url)) if r.status>=400 else None)
    page.on("requestfailed",lambda r: errors.append((r.failure,r.url)))
    get = page.locator

    def shot(name):
        page.evaluate("document.fonts.ready")
        page.wait_for_function("() => !document.getElementById('loadError').offsetHeight && "
                               "document.querySelector('#real').getContext('2d').getImageData(60,80,1,1).data[3]===255")
        page.evaluate("scrollTo(0,0)")
        page.screenshot(path=out/("mobile" if mobile else "desktop")/f"{name}.png")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    res = page.goto(url, wait_until="load")
    assert res.status==200, (res.status, url, page.title())
    assert get("#github").get_attribute("href")==REPO
    assert get("#reveal").bounding_box()["y"] + get("#reveal").bounding_box()["height"] <= height
    assert get("#reveal").inner_text()=="Reveal footage"
    assert get("#scrub").input_value()=="120" and get("#cover").is_hidden()
    shot("start")
    get("#reveal").click()
    assert get("#scrub").input_value()=="394" and "1.28 seconds" in get("h1").inner_text()
    assert "154 frames" in get("#lede").inner_text() and get("#missMark").is_visible()
    shot("reveal")
    results = page.evaluate("JSON.stringify(EXPERIMENT.scores)")
    before = get("#sim").screenshot()
    get("#angle").focus()
    get("#angle").press("Home")
    assert get("#angle").input_value()=="-5" and before != get("#sim").screenshot()
    assert "Δ" in get("#legend").inner_text()
    get("#speed").select_option(".25")
    get("#zh").click()
    assert page.evaluate("document.documentElement.lang")=="zh-CN"
    assert "1.28 秒" in get("h1").inner_text()
    assert get("#scrub").input_value()=="394" and get("#speed").input_value()==".25"
    assert get("#angle").input_value()=="-5" and page.evaluate("JSON.stringify(EXPERIMENT.scores)")==results
    shot("explore-zh")
    get("summary").click()
    assert get(".metrics table").is_visible() and get(".metrics svg").count()==4
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    get("#en").click()
    assert get(".metrics tbody tr").first.locator("td").nth(1).inner_text()=="1.28"
    assert get("#report").evaluate("e=>e.open")
    get("#startClicks").click()
    page.wait_for_function("() => document.querySelector('#mark').getContext('2d').getImageData(60,80,1,1).data[3]===255")
    for x,y in [(610,98),(808,136),(790,540)]:
        rect=get("#mark").bounding_box()
        get("#mark").click(position=dict(x=x*rect["width"]/1280,y=y*rect["height"]/720))
    with page.expect_download() as event:
        get("#download").click()
    clicks=json.loads(event.value.path().read_text())
    assert all(abs(a-b)<5 for xy,expected in zip(clicks,[[610,98],[808,136],[790,540]])
               for a,b in zip(xy,expected))
    (out/("mobile" if mobile else "desktop")/"clicks.json").write_text(json.dumps(clicks))
    get("#reset").click()
    assert get("#angle").input_value()=="0" and get("#speed").input_value()=="1"
    assert get("#scrub").input_value()=="120" and get("#missMark").is_hidden()
    assert get("#reveal").inner_text()=="Reveal footage"
    get("#cutTo").click()
    assert get("#cover").is_visible()
    get("#prev").click()
    assert get("#cover").is_hidden() and get("#scrub").input_value()=="239"
    get("#play").click()
    page.wait_for_function("() => Number(document.querySelector('#scrub').value)>248")
    get("#play").click()
    assert get("#cover").is_visible() and get("#play").get_attribute("aria-label")=="Play"
    get("#scrub").press("ArrowLeft")
    get("#scrub").press("Home")
    assert get("#scrub").input_value()=="0"
    page.keyboard.press("f")
    assert get("#scrub").input_value()=="394"
    page.keyboard.press("r")
    assert get("#scrub").input_value()=="120" and get("#cover").is_hidden()
    # Zero perturbation must match Python at every sample, including the held-out part.
    delta = page.evaluate("""() => {
        const d=EXPERIMENT, x=explore(d.parameters,d.times,0).flat(2);
        return Math.max(...d.rigid.flat(2).map((v,i)=>Math.abs(v-x[i])));
    }""")
    assert delta < 1e-6, delta
    assert not errors, errors
    if links:
        with page.expect_popup() as opened:
            get("#github").click()
        repo=opened.value
        repo.wait_for_url(REPO,wait_until="domcontentloaded")
        assert repo.url.rstrip("/")==REPO and SLUG in repo.title()
        repo.get_by_role("link", name="Sign in",exact=True).first.wait_for(state="attached")
        link=repo.locator(f'article a[href="{LIVE}"]').first
        link.wait_for(state="visible")
        link.click()
        repo.wait_for_url(LIVE)
        assert repo.locator("#reveal").inner_text()=="Reveal footage"
    print(f"PASS {width}×{height}, {url}, max JS discrepancy {delta:.2g} px, reciprocal links {links}",flush=True)
    ctx.close()


def suite(url, opts):
    out=opts.out
    for sub in ["desktop","mobile"]:
        (out/sub).mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which("chromium"))
        for size in [(1440,900),(390,844)]:
            check(browser,url,*size,out,opts.links)
        assets=browser.new_context()
        paths=[p.relative_to(ROOT/"docs").as_posix() for p in (ROOT/"docs").rglob("*")
               if p.is_file() and p.name!=".nojekyll"]
        # Fetch all sprites and scripts, even ones the short interaction skipped.
        inspector=assets.new_page()
        inspector.goto(url)
        for start in range(0,len(paths),6):
            checks=inspector.evaluate("""files => Promise.all(files.map(async path => {
                const r=await fetch(path);
                if(!r.ok) throw new Error(path+" returned "+r.status);
                const bytes=await crypto.subtle.digest("SHA-256",await r.arrayBuffer());
                return [path,Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('')];
            }))""",paths[start:start+6])
            for path,digest in checks:
                assert hashlib.sha256((ROOT/"docs"/path).read_bytes()).hexdigest()==digest, path
        print(f"PASS {len(paths)} assets match build byte for byte")
        browser.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--links",action="store_true",help="Also follow both public GitHub links")
    parser.add_argument("--out",type=Path,default=ROOT/"work"/"browser")
    opts=parser.parse_args()
    (ROOT/"work").mkdir(exist_ok=True)
    if opts.live:
        suite(LIVE,opts)
    else:
        with local() as url:
            suite(url,opts)
