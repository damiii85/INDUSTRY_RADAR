"""Run from repository root with Playwright and Edge already available.

Build first: node frontend/tests/analysis-loading/build.mjs
No backend, credentials or external AI requests are used.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'data/processed/quality-tools'))
from playwright.sync_api import sync_playwright

OUT = ROOT / 'data/processed/analysis-loading'
URL = (OUT / 'preview.html').as_uri()
checks = []
errors = []

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        headless=True,
    )

    def new_page(width=1365, standalone=False, reduced=False):
        page = browser.new_page(viewport={'width': width, 'height': 1000},
                                reduced_motion='reduce' if reduced else 'no-preference')
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(URL + ('?standalone' if standalone else ''))
        return page

    def start(page, mode, delay=1000, fail=False):
        page.evaluate('([mode,delay,fail]) => Object.assign(window.__test.responses[mode], {delay,fail})', [mode, delay, fail])
        if mode == 'analysis':
            page.locator('#company-analysis .consent input').check()
            button = page.get_by_role('button', name='AI 추천 준비하기', exact=True)
            loader = page.locator('#company-analysis .analysis-loading')
        else:
            button = page.get_by_role('button', name='AI 추천 보기', exact=True)
            loader = page.locator('.recommendations .analysis-loading')
        button.wait_for()
        page.wait_for_function('''mode => {
          const label=mode==='analysis'?'AI 추천 준비하기':'AI 추천 보기';
          return [...document.querySelectorAll('button')].some(b=>b.textContent.trim()===label&&!b.disabled);
        }''', arg=mode)
        # Dispatch twice in one event loop to exercise the in-handler duplicate guard.
        button.evaluate("button => {button.click(); button.dispatchEvent(new MouseEvent('click', {bubbles:true}))}")
        loader.wait_for()
        return loader

    for mode in (() if '--rag-only' in sys.argv else ('analysis', 'compare')):
        for delay in (1000, 5000, 7500, 15500):
            page = new_page()
            loader = start(page, mode, delay)
            page.wait_for_function("mode => window.__test.requests.some(r=>r.mode===mode&&r.method==='POST')", arg=mode)
            expected = max(7500, delay)
            # Must still be loading just before the presentation deadline.
            page.wait_for_function('''([mode,deadline])=>performance.now()-window.__test.requests.find(r=>r.mode===mode&&r.method==='POST').started>=deadline''', arg=[mode, expected - 350])
            assert loader.count() == 1, (mode, delay, 'completed too early')
            if delay > 7500:
                assert loader.get_attribute('data-scene') == 'ai'
            loader.wait_for(state='detached', timeout=20000)
            elapsed = page.evaluate("mode => performance.now()-window.__test.requests.find(r=>r.mode===mode&&r.method==='POST').started", mode)
            assert expected - 30 <= elapsed < expected + 1200, (mode, delay, elapsed)
            posts = page.evaluate("mode=>window.__test.requests.filter(r=>r.mode===mode&&r.method==='POST').length", arg=mode)
            assert posts == 1
            assert page.locator('.feature-grid' if mode == 'analysis' else '.result-summary').count() == 1
            checks.append(dict(mode=mode, response_ms=delay, result_ms=round(elapsed), posts=posts))
            print(json.dumps(checks[-1]), flush=True)
            page.close()

        page = new_page()
        loader = start(page, mode, 300, fail=True)
        page.get_by_role('alert').filter(has_text='검증용 요청 실패').wait_for()
        assert loader.count() == 0
        assert page.evaluate("mode=>performance.now()-window.__test.requests.find(r=>r.mode===mode&&r.method==='POST').started", mode) < 1500
        assert page.evaluate("mode=>window.__test.requests.filter(r=>r.mode===mode&&r.method==='POST').length", arg=mode) == 1
        checks.append(dict(mode=mode, failure_immediate=True))
        page.close()

        for delay, action in ((15000, 'unmount'), (100, 'unmount'), (15000, 'logout'),
                              (100, 'logout'), (100, 'scope')):
            page = new_page()
            loader = start(page, mode, delay)
            page.wait_for_timeout(350)
            if action == 'logout':
                page.evaluate('window.__test.auth.user = null')
            elif action == 'scope':
                page.evaluate('window.__test.changeProfile()' if mode == 'analysis' else 'window.__test.changeCompany()')
            else:
                page.evaluate('window.__test.unmount()')
            loader.wait_for(state='detached')
            page.wait_for_timeout(400)
            assert page.evaluate('window.__timers.size') == 0, (mode, action, page.evaluate('[...window.__timers]'))
            assert page.locator('.feature-grid, .result-summary').count() == 0
            if delay > 1000:
                assert page.evaluate("mode=>window.__test.requests.find(r=>r.mode===mode&&r.method==='POST').aborted", mode)
            checks.append(dict(mode=mode, cancel=action, during='request' if delay > 1000 else 'minimum_wait', timers=0))
            page.close()

    for delay, fail, unmount in ((1000, False, False), (8300, False, False), (300, True, False), (15000, False, True)):
        page = new_page(390)
        assert page.get_by_text('RAG 초기 기능', exact=True).count() == 0
        page.evaluate('([delay,fail])=>Object.assign(window.__test.responses.rag,{delay,fail})', [delay, fail])
        page.locator('.chat-consent input').check()
        page.locator('.composer textarea').fill('실제 양산 근거가 있나요?')
        page.get_by_role('button', name='질문 보내기').evaluate("button=>{button.click();button.dispatchEvent(new MouseEvent('click',{bubbles:true}))}")
        loader = page.locator('.evidence-chat .analysis-loading')
        loader.wait_for()
        assert loader.get_attribute('data-scene') == 'ai'
        assert loader.locator('.scene-message').inner_text() == '공시에서 답의 근거를 찾고 있어요'
        if unmount:
            page.evaluate('window.__test.unmount()')
            loader.wait_for(state='detached')
            page.wait_for_timeout(400)
            assert page.evaluate('window.__timers.size') == 0
            assert page.evaluate("window.__test.requests.find(r=>r.mode==='rag'&&r.method==='POST').aborted")
        else:
            if delay > 7500:
                page.wait_for_timeout(6800)
                assert loader.get_attribute('data-scene') == 'ai'
            loader.wait_for(state='detached', timeout=10000)
            if fail:
                assert page.get_by_text('검증용 요청 실패', exact=True).count() == 1
            else:
                assert page.get_by_text('선택한 공시에서 확인할 수 없어요.', exact=True).count() == 1
                elapsed = page.evaluate("performance.now()-window.__test.requests.find(r=>r.mode==='rag'&&r.method==='POST').started")
                assert elapsed < delay + 1200, elapsed
        assert page.evaluate("window.__test.requests.filter(r=>r.mode==='rag'&&r.method==='POST').length") == 1
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        checks.append(dict(mode='rag', delay=delay, failure=fail, unmount=unmount, final_scene_only=True))
        page.close()

    for width in (1365, 390, 320):
        page = new_page(width, standalone=True)
        loader = page.locator('.analysis-loading')
        frames = []
        for index, scene in enumerate(('report', 'analysis', 'radar', 'transition', 'ai')):
            page.wait_for_function('scene=>document.querySelector(".analysis-loading").dataset.scene===scene', arg=scene)
            page.wait_for_timeout(300)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert loader.locator('.scene-graphic').last.evaluate('im=>im.complete && im.naturalWidth===512')
            frame = loader.bounding_box()
            frames.append(round(frame['height']))
            page.screenshot(path=str(OUT / f'{width}-{index+1}-{scene}.png'), full_page=True)
        assert max(frames) - min(frames) <= 1, frames
        loader.get_by_role('button', name='움직임 멈추기').click()
        assert loader.locator('.scene-graphic').evaluate('im=>getComputedStyle(im).animationPlayState') == 'paused'
        checks.append(dict(width=width, scenes=5, stable_height=frames[0], overflow=False, pause=True))
        page.close()

    page = new_page(390, standalone=True, reduced=True)
    assert page.locator('.scene-graphic').evaluate('im=>getComputedStyle(im).animationName') == 'none'
    page.wait_for_timeout(1700)
    assert page.locator('.analysis-loading').get_attribute('data-scene') == 'analysis'
    assert page.locator('.analysis-scene').count() == 1
    checks.append(dict(reduced_motion=True, scene_updates=True))
    page.close()

    # Verify WebP alpha, aspect ratio and dimensions in the browser decoder.
    page = new_page(1365, standalone=True)
    assets = page.evaluate(r'''async () => {
      const urls=[...document.scripts].at(-1).textContent.match(/data:image\/webp;base64,[A-Za-z0-9+/=]+/g);
      return Promise.all([...new Set(urls)].map(async src=>{
        const image=new Image();image.src=src;await image.decode();
        const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
        const ctx=c.getContext('2d');ctx.drawImage(image,0,0);
        const data=ctx.getImageData(0,0,c.width,c.height).data;
        let transparent=0,solid=0;
        for(let i=3;i<data.length;i+=4){if(data[i]===0)transparent++;if(data[i]>200)solid++}
        return {width:image.width,height:image.height,transparent,solid};
      }));
    }''')
    assert len(assets) == 5 and all(a['width'] == 512 and a['height'] == 512 and a['transparent'] > 1000 and a['solid'] > 1000 for a in assets), assets
    page.close()
    browser.close()

assert not errors, errors
source = Path(r'C:/Users/pc/Downloads/파스텔 블루 데이터 로딩 과정.png')
original = ROOT / 'docs/design/assets/analysis-loading-original.png'
if source.exists():
    assert hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(original.read_bytes()).digest()
result = dict(checks=checks, assets=assets, page_errors=errors, external_ai_calls=0)
(OUT / ('rag-browser-check.json' if '--rag-only' in sys.argv else 'browser-check.json')).write_text(json.dumps(result, indent=2), encoding='utf-8')
print('All loading checks passed.', flush=True)
