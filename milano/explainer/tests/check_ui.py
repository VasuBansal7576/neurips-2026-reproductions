"""Offline browser integration test using measured trajectories. No server."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]


def check():
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks")
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("MILANO_CHROMIUM"),headless=True,
                args=["--disable-gpu","--disable-background-networking","--no-first-run","--renderer-process-limit=1","--disable-sync","--disable-extensions"])
        print("Local offline browser",browser.version)
        ctx=browser.new_context(offline=True,reduced_motion="reduce",viewport={"width":1320,"height":800})
        page=ctx.new_page()
        errors=[];requests=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r: requests.append(r.url.split(':')[0]))
        page.goto((root/'index.html').as_uri())
        page.wait_for_function('document.body.dataset.state!==undefined',timeout=5000)
        assert page.locator('body').get_attribute('data-state')=='ready',page.locator('#lesson').text_content()
        def numbers():
            return [page.locator('#'+k).text_content() for k in ('mass','count','rho')]
        print("Start planning+scoring masked",numbers())
        assert numbers()==['0%','236','0.7972']
        for width,height in ((1320,800),(1080,720),(768,1024),(390,844),(320,680)):
            page.set_viewport_size({'width':width,'height':height})
            actual=page.evaluate('''() => [document.body.scrollWidth,document.documentElement.scrollHeight,document.querySelector('#plan-map').clientWidth, document.querySelector('#lesson').getBoundingClientRect().bottom]''')
            print("Viewport",width,height,"content and map dimensions",actual)
            assert actual[0]<=width,actual
            if width>=1000:
                assert actual[1]<=height+15,actual
        page.set_viewport_size({'width':1280,'height':800})
        page.locator('#judge').focus()
        page.keyboard.press('Space')
        print("Scoring off",numbers())
        assert numbers()==['0%','236','0.7227']
        page.locator('#plan').click()
        print("Both off",numbers())
        assert numbers()==['6.687%','2,602','0.8731']
        page.locator('#judge').click()
        print("Only scoring masked",numbers())
        assert numbers()==['6.687%','2,602','0.6759']
        page.locator('#zoom').click()
        assert page.locator('#zoom').get_attribute('aria-pressed')=='true'
        assert numbers()==['6.687%','2,602','0.6759']
        page.locator('#reset').click()
        assert numbers()==['0%','236','0.7972']
        assert page.locator('#zoom').get_attribute('aria-pressed')=='false'
        print("PASS zoom, four combinations, reset and space-key activation")
        # Re-read the real page with a deliberately invalid in-memory sample checksum.
        page.add_init_script("""let saved; Object.defineProperty(window,'Evidence',{
                set(x){ x.samples[0].sha256='0'.repeat(64); saved=x; },get(){return saved;}
        });""")
        page.reload()
        page.wait_for_function('document.body.dataset.state==="failed"',timeout=4000)
        assert not page.locator('#lab').is_visible()
        print("PASS corrupted export hidden, browser feedback",page.locator('#lesson-title').text_content())
        assert not errors,errors
        assert len(set(requests)-{'file'})==0,requests
        print("PASS file-only browser requests",len(requests),"errors",len(errors))
        ctx.close();browser.close()


if __name__=="__main__":
    check()
