"""Optional real browser smoke test. Requires playwright + Chromium."""
import json,subprocess,sys,tempfile,pathlib,os,shutil
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory() as d:
    process=subprocess.Popen([sys.executable,'-u',str(ROOT/'engine/service.py'),'--db',str(pathlib.Path(d)/'library.sqlite3')],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        s=json.loads(process.stdout.readline())
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=shutil.which('chromium') or None,headless=True,args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1536,'height':1050},device_scale_factor=1)
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(s['url']+'#token='+s['token']);page.wait_for_selector('#surfaces tr');assert page.locator('#surfaces tr').count()==14
            page.select_option('#backend','paraxial');page.click('#analyze');page.wait_for_function("document.querySelector('#metrics').innerText.includes('5.5000')")
            assert 'First-order' in page.locator('#chart').text_content();assert not errors,errors
            if os.environ.get('OPTICAL_SCREENSHOT'):page.screenshot(path=os.environ['OPTICAL_SCREENSHOT'],full_page=True)
            page.locator('input[data-i="0"][data-k="curvature"]').fill('0.18');page.locator('input[data-i="0"][data-k="curvature"]').press('Tab');page.click('#save');page.wait_for_function("document.querySelector('#selected').innerText.includes('parent 7p-seed')")
            page.click('#analyze');page.wait_for_function("document.querySelector('#logs').innerText.split('\\n')[0].includes('Analysis saved')")
            page.click('#optimize');page.wait_for_function("document.querySelector('#logs').innerText.split('\\n')[0].includes('Optimization child')")
            assert not errors,errors
            print('Browser smoke test passed: load, analysis, edit, branch, optimization, chart')
            browser.close()
    finally:process.terminate();process.wait(timeout=5)
