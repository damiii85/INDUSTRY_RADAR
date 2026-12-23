"""Production-build UI checks, using exported public API responses.

Requires an existing Playwright/Edge environment and Vite preview at 127.0.0.1:4175.
"""
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'data/processed/quality-tools'))
from playwright.sync_api import sync_playwright

OUT = ROOT / 'data/processed/public-discovery'
fixtures = json.loads((OUT / 'fixtures.json').read_text(encoding='utf-8'))
BASE = 'http://127.0.0.1:4175'
checks = []
errors = []
calls = []
fail_next = False


def respond(route):
    global fail_next
    request = route.request
    url = urlparse(request.url)
    params = {k: v[-1] for k, v in parse_qs(url.query).items()}
    calls.append({'method': request.method, 'path': url.path})
    status = 200
    if url.path == '/api/accounts/csrf/':
        data = {'csrf_token': 'test-only'}
    elif url.path == '/api/accounts/session-status/':
        data = {'has_refresh_cookie': False}
    elif url.path == '/api/accounts/token/refresh/':
        status, data = 401, {'error': {'message': '로그인이 필요합니다.'}}
    elif url.path == '/api/companies/':
        if fail_next:
            fail_next = False
            route.fulfill(status=503, content_type='application/json', body=json.dumps({'error': {'message': '검증용 연결 오류'}}))
            return
        rows = fixtures['companies']
        if params.get('q'):
            q = params['q'].lower()
            rows = [r for r in rows if q in r['name'].lower() or q in r['stock_code'].lower() or q == r['corp_code']]
        if params.get('industry'):
            rows = [r for r in rows if params['industry'] in (r['industry_category'], r['industry_code'])]
        if params.get('industry_group'):
            rows = [r for r in rows if r['industry_group'] == params['industry_group']]
        if params.get('has_reports') == 'true':
            rows = [r for r in rows if r['collected_years']]
        if params.get('year'):
            rows = [r for r in rows if int(params['year']) in r['collected_years']]
        if params.get('ordering') == 'name':
            rows = sorted(rows, key=lambda r: (r['name'], r['corp_code']))
        page = int(params.get('page', 1))
        size = int(params.get('page_size', 20))
        data = {'count': len(rows), 'results': rows[(page - 1) * size:page * size], 'filters': fixtures['filters']}
    elif url.path == '/api/companies/suggestions/':
        data = {'results': []}
    elif url.path.startswith('/api/companies/'):
        parts = url.path.strip('/').split('/')
        others = {**fixtures['historical'], **fixtures.get('research_only', {})}
        selected = fixtures if parts[2] == str(fixtures['company_id']) else others[parts[2]]
        key = {'reports': 'reports', 'research-evidence': 'research', 'revenue-structures': 'revenue'}.get(parts[3] if len(parts) > 3 else '', 'detail')
        data = selected[key]
    else:
        raise AssertionError(f'Unexpected API request: {request.method} {url.path}')
    route.fulfill(status=status, content_type='application/json', body=json.dumps(data, ensure_ascii=False))


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', headless=True)
    for width in (1365, 390, 320):
        page = browser.new_page(viewport={'width': width, 'height': 950})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.route('**/api/**', respond)
        page.goto(BASE)
        page.get_by_role('link', name='회원가입', exact=True).wait_for()
        assert page.locator('.account-links a[href="/companies"]').count() == 1
        assert page.locator('.account-links a[href="/insights"]').count() == 1
        assert page.locator('.feature-list li').count() == 3
        assert page.locator('.journey-list li').count() == 3
        assert page.locator('.primary-link').get_attribute('href') == '/companies'
        assert page.locator('.journey-action a').get_attribute('href') == '/login?next=%2Fmypage'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(OUT / f'home-{width}.png'), full_page=True)
        page.locator('.primary-link').click()
        page.locator('tbody tr').first.wait_for()
        assert page.locator('.industry-chips button').count() >= 2
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(OUT / f'discovery-{width}.png'), full_page=True)
        page.locator('.search-guide summary').click()
        assert page.locator('#search-guide-description').is_visible()
        page.get_by_role('combobox', name='기업명 또는 종목코드').fill('현대자동차')
        page.get_by_role('button', name='검색', exact=True).click()
        page.locator('.company-name').first.wait_for()
        assert page.locator('input[type="search"]').input_value() == '현대자동차'
        assert page.locator('tbody tr').count() >= 1
        assert 'q=' in page.url
        page.locator('.company-name').first.click()
        page.locator('.overview-section').first.wait_for()
        assert urlparse(page.url).path == f"/companies/{fixtures['company_id']}"
        assert page.locator('.report-panel').first.locator('a').get_attribute('href').startswith('https://dart.')
        assert page.get_by_text('로그인', exact=True).count() >= 1
        assert page.locator('.overview-section .business-overview').count() >= 1
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('.report-panel').first.screenshot(path=str(OUT / f'guest-report-{width}.png'))
        page.goto(BASE + '/companies')
        page.locator('tbody tr').first.wait_for()
        assert page.locator('tbody tr').count() == 20
        assert 'browse=all' in page.url
        first = page.locator('.company-name').first.inner_text()
        page.get_by_role('button', name='다음', exact=True).click()
        page.wait_for_function('text=>document.querySelector(".company-name")?.textContent.trim()!==text', arg=first)
        assert 'page=2' in page.url
        page.reload()
        page.locator('tbody tr').first.wait_for()
        assert page.locator('.pagination').inner_text().find('2 /') >= 0
        industry_select = page.locator('select[aria-label="산업 분류"]')
        selected_industry = industry_select.locator('option').nth(1).get_attribute('value')
        industry_select.select_option(selected_industry)
        page.wait_for_function('location.search.includes("industry_group=") && location.search.includes("page=1")')
        expected_count = min(20, len([r for r in fixtures['companies'] if selected_industry == r['industry_group']]))
        page.wait_for_function('n=>document.querySelectorAll("tbody tr").length===n', arg=expected_count)
        page.locator('select[aria-label="수집 보고서 사업연도"]').select_option('2025')
        page.wait_for_function('location.search.includes("year=2025") && location.search.includes("page=1")')
        page.get_by_role('button', name='검색·필터 초기화', exact=True).click()
        page.locator('tbody tr').first.wait_for()
        assert 'industry_group=' not in page.url and 'year=' not in page.url
        search = page.get_by_role('combobox', name='기업명 또는 종목코드')
        search.fill('005380')
        page.get_by_role('button', name='검색', exact=True).click()
        page.locator('.company-name').first.wait_for()
        assert '005380' in page.locator('tbody').inner_text()
        search.fill('없는기업검증문자열')
        page.get_by_role('button', name='검색', exact=True).click()
        page.get_by_text('검색 조건에 맞는 기업이 없어요.', exact=True).wait_for()
        search.fill('현대자동차')
        fail_next = True
        page.get_by_role('button', name='검색', exact=True).click()
        page.get_by_role('alert').wait_for()
        assert '검증용 연결 오류' in page.get_by_role('alert').inner_text()
        page.get_by_role('button', name='다시 시도', exact=True).click()
        page.locator('.company-name').first.wait_for()
        search.fill('')
        page.get_by_role('button', name='검색', exact=True).click()
        page.wait_for_function('document.querySelectorAll("tbody tr").length===20')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        checks.append(dict(width=width, public_navigation=True, original_features_preserved=True,
                           industry_navigation=True, guest_report=True, browse_and_pagination=True,
                           industry_and_year_filter=True, leading_zero=True, empty_error_retry=True, no_overflow=True))
        page.close()

    for width in (1365, 390, 320):
        for company_id, historical in fixtures['historical'].items():
            page = browser.new_page(viewport={'width': width, 'height': 950})
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.route('**/api/**', respond)
            page.goto(BASE + f'/companies/{company_id}?year=2025')
            page.locator('.revenue table').first.wait_for()
            notice = page.locator('.available-revenue').inner_text()
            assert '2025' in notice and '2024' in notice and '별도로' in notice
            periods = page.locator('.period-heading h3').all_text_contents()
            assert periods[0] == '2024년'
            samsung = '삼성전자' in historical['detail']['name']
            if len(historical['revenue']['results']) == 2:
                assert periods == ['2024년', '2023년']
                assert ('1,748,877' if samsung else '91,224') in page.locator('.revenue').inner_text()
            else:
                assert '156,912' in page.locator('.revenue').inner_text()
            page.locator('.revenue-proofs summary').first.click()
            assert page.locator('.revenue-proofs blockquote').first.is_visible()
            if len(periods) == 1:
                assert '편광필름' in page.locator('.revenue-proofs').inner_text()
            if samsung:
                assert '내부거래' in page.locator('.internal-sales-note').first.inner_text()
                harman = page.locator('.revenue article').first.locator('tbody tr').filter(has_text='Harman')
                assert harman.locator('td').nth(1).inner_text() == '확인된 값 없음'
                assert page.locator('.research .patent').count() == 3
                assert page.locator('.research .statistic').count() == 2
                assert '반도체 제조업 생산지수' in page.locator('.research').inner_text()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('.revenue').screenshot(path=str(OUT / f'historical-revenue-{company_id}-{width}.png'))
            checks.append({'historical_company': company_id, 'width': width, 'periods': periods, 'source_scope_visible': True})
            page.close()

    for company_id in fixtures.get('research_only', {}):
        page = browser.new_page(viewport={'width': 390, 'height': 950})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.route('**/api/**', respond)
        page.goto(BASE + f'/companies/{company_id}')
        page.locator('.research .statistic').first.wait_for()
        assert page.locator('.research .statistic').count() == 2
        assert page.locator('.research .patent').count() == 3
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        checks.append({'research_company': company_id, 'patents': 3, 'industry_series': 2})
        page.close()

    page = browser.new_page(viewport={'width': 390, 'height': 950})
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.route('**/api/**', respond)
    def member_auth(route):
        path = urlparse(route.request.url).path
        data = ({'has_refresh_cookie': True} if path.endswith('/session-status/') else
                {'user': {'id': 7, 'nickname': '검증회원'}} if path.endswith('/me/') else
                {'csrf_token': 'test-only', 'access': 'test-only'})
        route.fulfill(status=200, content_type='application/json', body=json.dumps(data))
    page.route('**/api/accounts/**', member_auth)
    page.goto(BASE)
    page.get_by_role('button', name='로그아웃', exact=True).wait_for()
    assert page.locator('.journey-action a').get_attribute('href') == '/mypage'
    assert page.locator('.account-links a[href="/companies"]').count() == 1
    assert page.locator('.account-links a[href="/mypage"]').count() == 1
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    checks.append({'member_navigation': True, 'profile_cta': '/mypage'})
    page.close()
    browser.close()

assert not errors, errors
assert not [c for c in calls if c['path'] in ('/api/benchmark/me/analysis/', '/api/benchmark/me/recommendations/', '/api/radar/chat/')]
result = {'checks': checks, 'page_errors': errors, 'external_ai_calls': 0}
(OUT / 'browser-check.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result))
