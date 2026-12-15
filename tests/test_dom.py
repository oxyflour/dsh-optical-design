"""Offline DOM harness: real UI JS + real Python App; no network/navigation.
The HTTP boundary is independently tested by tests/bridge.test.mjs.
"""
import json,sys,tempfile,pathlib,os,shutil
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT/'engine'))
from service import App
with tempfile.TemporaryDirectory() as d:
    app=App(pathlib.Path(d)/'library.sqlite3')
    def dispatch(_source,body):
        try:return {'ok':True,'data':app.call(body['op'],body.get('args',{}))}
        except Exception as e:return {'ok':False,'error':str(e)}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=shutil.which('chromium') or None,headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1536,'height':1050},device_scale_factor=1);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.expose_binding('opticalTestDispatch',dispatch)
        html=(ROOT/'ui/index.html').read_text().replace('<link rel="stylesheet" href="/style.css">','').replace('<script type="module" src="/app.js"></script>','')
        page.set_content(html);page.add_style_tag(content=(ROOT/'ui/style.css').read_text());page.evaluate('''() => {Object.defineProperty(window,'sessionStorage',{value:{getItem:()=>null,setItem:()=>{}}});window.fetch=async (_url,options)=>{let result=await window.opticalTestDispatch(JSON.parse(options.body));return {ok:result.ok,json:async()=>result}};}''')
        page.add_script_tag(content=(ROOT/'ui/app.js').read_text());page.wait_for_selector('#surfaces tr');assert page.locator('#surfaces tr').count()==14
        page.select_option('#backend','paraxial');page.click('#analyze');page.wait_for_function("document.querySelector('#metrics').innerText.includes('5.5000')")
        assert 'First-order' in page.locator('#chart').text_content();assert not errors,errors
        if os.environ.get('OPTICAL_SCREENSHOT'):page.screenshot(path=os.environ['OPTICAL_SCREENSHOT'],full_page=True)
        page.locator('input[data-i="0"][data-k="curvature"]').fill('0.18');page.locator('input[data-i="0"][data-k="curvature"]').press('Tab');page.click('#save');page.wait_for_function("document.querySelector('#selected').innerText.includes('parent 7p-seed')")
        page.click('#analyze');page.wait_for_function("document.querySelector('#logs').innerText.split('\\n')[0].includes('Analysis saved')")
        page.click('#optimize');page.wait_for_function("document.querySelector('#logs').innerText.split('\\n')[0].includes('Optimization child')")
        assert not errors,errors
        print('Offline DOM test passed: actual UI + actual App; HTTP transport mocked. Load, analysis, edit, branch, optimization, chart.')
        browser.close()
