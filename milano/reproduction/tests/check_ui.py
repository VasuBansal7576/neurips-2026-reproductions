"""Offline browser integration test using measured trajectories. No server."""
import csv
from hashlib import sha256
import json
import math
from struct import pack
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
        ctx=browser.new_context(offline=True,reduced_motion="reduce",viewport={"width":1350,"height":890})
        page=ctx.new_page()
        errors=[]; requests=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r: requests.append(r.url.split(':')[0]))
        page.set_default_timeout(4500)
        page.goto((root/'index.html').as_uri())
        page.wait_for_function('document.body.dataset.state!==undefined',timeout=7000)
        assert page.locator('body').get_attribute('data-state')=='ready',page.locator('#status').text_content()
        def stats():
            return [page.locator('#'+k).text_content() for k in ('left-rho','left-inside','right-rho','right-inside')]
        print("Native viewer","initial",stats(),page.locator("#status").text_content())
        for w,h in [(1350,890),(1024,770),(768,1024),(390,844),(320,690)]:
            page.set_viewport_size({"width":w,"height":h})
            bounds=page.evaluate('''()=>[document.body.scrollWidth,document.documentElement.scrollHeight,document.querySelector("#left-map").clientWidth,document.getElementById("right-inside").getBoundingClientRect().bottom]''')
            print("Screen",w,h,"extent, map and metric",bounds)
            assert bounds[0]<=w,bounds
        page.set_viewport_size({"width":1310,"height":860})
        r=json.loads((root/"results.json").read_text())
        # Reconstruct the exact ordered little-endian positions from native browser exports.
        for side, method in (("left", "cfm"), ("right", "warp")):
            record = r["per_seed"][method][0]
            with page.expect_download() as event:
                page.locator(f"#{side}-csv").click()
            stream = sha256()
            hits = outside = count = 0
            with open(event.value.path(), newline="") as handle:
                for row in csv.DictReader(handle):
                    assert int(row["sample_index"]) == count
                    x, y = float(row["x"]), float(row["y"])
                    stream.update(pack("<dd", x, y))
                    entered = math.hypot(x - .19, y - .03) <= .10
                    square = max(abs(x), abs(y)) <= 1
                    assert entered == int(row["inside_disc"])
                    assert square == int(row["in_square"])
                    hits += int(entered)
                    outside += int(not square)
                    count += 1
            assert (hits, outside, count) == (record["inside"], record["outside_square"], record["n"])
            assert stream.hexdigest() == record["pos_sha256_le"]
            print("PASS lossless native CSV", method, record["seed"], count, "hits", hits, "outside", outside)
        assert page.locator('#means tbody tr').count()==4 and page.locator('#native tbody tr').count()==6
        for idx,s in enumerate((21,42,63)):
            page.locator(f'[data-seed="{s}"]').click()
            for mode in ['equal','coarse','native']:
                page.locator("#control").select_option(mode)
                if mode=="native":expect=r['per_seed']
                else:expect=r['controls'][{'coarse':'coarse_50','equal':'equal_12800'}[mode]]['rows']
                read=stats()
                for j,key in enumerate(('cfm','warp')):
                    source_row=expect[key][idx]
                    for t,k in enumerate(('rho','inside_pct')):
                        val=float(read[2*j+t].replace('%',''))
                        assert math.isclose(val,source_row[k],abs_tol=.0000501),(s,mode,read,k,source_row[k])
            page.locator(f'[data-fit="{s}"]').click()
            assert f'Fit {s}' in page.locator('#angle-note').inner_text()
            assert page.locator('#draws tbody tr').count()==16 and page.locator(".charts svg circle").count()==32
            extra=json.loads((root/"diagnostics/excursions.json").read_text())
            page.locator('#draw-scope').select_option('equal')
            assert "12,800 positions each" in page.locator('#angle-note').inner_text()
            assert f"Both improve in {extra['fresh_comparison'][idx]['both']} of 16" in page.locator('#angle-note').inner_text()
            rows=page.locator('#draws tbody tr').all_text_contents()
            assert len(rows)==16 and all(z.count('12,800')==2 for z in rows)
            page.locator('#draw-scope').select_option('native')
            assert "25,400 and 25,600" in page.locator('#angle-note').inner_text()
        page.locator('#see-crossings').click()
        assert page.locator('#geometry').is_checked()
        for s,hidden in [(63,22),(42,20),(21,26)]:
            page.locator(f'[data-seed="{s}"]').click()
            assert f"{hidden} learned and 0 time-warp" in page.locator('#geometry-note').inner_text()
            assert {21:"3 of 13",42:"0 of 10",63:"4 of 11"}[s]+" distinct selected intervals" in page.locator('#geometry-note').inner_text()
            prev=stats()
            page.locator("#geometry").uncheck()
            assert stats()==prev
            page.locator("#geometry").check()
        page.locator("#geometry-view").scroll_into_view_if_needed()
        page.locator("#geometry-view").evaluate("e=>e.scrollIntoView({block:'start'})")
        print("PASS interpolation counts, post-hoc midpoint queries and unchanged point metrics")
        page.locator('#open-diagnostic').click()
        assert page.locator('#geometry-view').is_hidden()
        assert stats()==["0.7972","0.9219%","0.6759","10.1641%"],stats()
        page.locator('#left-map').focus()
        page.keyboard.press("ArrowUp")
        assert "Cell" in page.locator('#readout').text_content()
        assert page.locator('.scope.active').count()==3
        page.keyboard.press("Escape")
        assert not page.locator('#readout').is_visible()
        page.locator('#horizon').focus()
        page.keyboard.press('Home')
        page.wait_for_function('document.querySelector("#amount").textContent==="1%"')
        assert "400 points" in page.locator('#left-sub').text_content()
        page.locator('#control').select_option('equal')
        assert "200 points" in page.locator('#right-sub').text_content()
        with page.expect_download() as event:
            page.locator('#left-csv').click()
        trace=event.value
        with open(trace.path(),newline="") as f:
            vals=list(csv.DictReader(f))
        assert len(vals)==200
        assert "200 inside" in page.locator('#left-denom').text_content()
        assert int(page.locator('#left-denom').text_content().split()[0])==sum(int(x["inside_disc"]) for x in vals)
        print("CSV count and inside flags verified",len(vals),"points")
        for k in ["density","error","points"]:
            page.locator(f'[data-view="{k}"]').click()
            assert page.locator(f'[data-view="{k}"]').get_attribute('aria-pressed')=='true'
        page.locator('#zoom').click()
        assert page.locator('#zoom').get_attribute('aria-pressed')=='true'
        page.locator('#reset').click()
        assert stats()==["0.7972","0.9219%","0.6759","10.1641%"]
        assert page.locator('#zoom').get_attribute('aria-pressed')=='false'
        # A corrupted digest in memory must hide the viewer without changing the download.
        page.add_init_script("""let stored; Object.defineProperty(window, 'Evidence', {
                        set(x){ x.samples["21"].cfm.sha256='0'.repeat(64); stored=x; },get(){return stored;}
        });""")
        page.reload()
        page.wait_for_function('document.body.dataset.state==="failed"', timeout=6500)
        assert not page.locator("#workspace").is_visible()
        print("PASS corrupted evidence hidden", page.locator("#status").text_content())
        assert not errors,errors
        assert set(requests)<={'file','blob'},requests
        print("PASS scores, layouts, keyboard, linked cells, cutoff, matched subset, CSV and reset. File-only resources",len(requests))
        ctx.close();browser.close()



if __name__=="__main__":check()
