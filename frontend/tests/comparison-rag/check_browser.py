"""UI contract tests with mocked public evidence; never call DART/GMS or write DB.

Run Vite at 127.0.0.1:5177 and this script with the existing Playwright environment.
"""
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'temp/browser-validation'))
from playwright.sync_api import sync_playwright

POSTS = []
ERRORS = []
REQUESTS = []
NAMES = {1: '등록 기업', 2: '분석 기업', 3: '새 분석 기업'}


def respond(route):
    request = route.request
    url = urlparse(request.url)
    params = parse_qs(url.query)
    path = url.path
    REQUESTS.append((path, params))
    if path.endswith('/session-status/'):
        data = {'has_refresh_cookie': True}
    elif path.endswith('/csrf/'):
        data = {'csrf_token': 'test-only'}
    elif path.endswith('/token/refresh/'):
        data = {'access': 'test-only'}
    elif path.endswith('/me/'):
        data = {'user': {'id': 1, 'nickname': '검증 회원', 'requires_consent': False}}
    elif path == '/api/accounts/me/analysis-target/':
        data = {'target': company(3)}
    elif path == '/api/companies/':
        query = params.get('q', [''])[0]
        data = {'results': [company(pk) for pk, name in NAMES.items() if query in name]}
    elif path.startswith('/api/companies/'):
        parts = path.strip('/').split('/')
        pk = int(parts[2])
        kind = parts[3] if len(parts) > 3 else ''
        if kind == 'reports':
            data = {'results': []}
        elif kind == 'financials':
            data = {'available_scopes': [], 'financial_metrics': None, 'history': [], 'operations': []}
        elif kind == 'revenue-structures':
            data = {'results': []}
        elif kind == 'research-evidence':
            data = {'statistics': []}
        elif not kind:
            data = company(pk)
        else:
            raise AssertionError(f'Unexpected company API: {path}')
    elif path == '/api/radar/chat/':
        data = {'quota': {'enabled': False, 'remaining': 100}}
    elif path == '/api/radar/company-chat/' and request.method == 'GET':
        left = int(params['company_id'][0])
        right = int(params.get('peer_id', ['0'])[0])
        single = not right and left == 3
        if not right and not single:
            left, right = 1, left
        data = {
            'comparison': not single, 'strategy': 'two-company-disclosure-lexical-v1',
            'quota': {'enabled': False, 'remaining': 100}, 'today': '2026-12-23',
            'company': {'company_id': left, 'company_name': NAMES[left], 'years': [2023, 2024]},
            'peer': None if single else {'company_id': right, 'company_name': NAMES[right], 'years': [2024]},
            'scope_notice': '',
            'suggested_questions': ['두 기업의 주요 사업을 공시 근거로 비교해 주세요.'] if 'years' in params else [],
        }
    elif path == '/api/radar/company-chat/' and request.method == 'POST':
        body = request.post_data_json
        POSTS.append(body)
        left, right = body['company_id'], body['peer_id']
        quote = '등록 기업의 주요 사업은 로봇 부품 제조입니다.'
        proof = {
            'company_id': left, 'company_name': NAMES[left], 'company_role': 'company',
            'source_block_id': 101, 'source_id': 'block:101:0', 'source_kind': 'paragraph',
            'quote': quote, 'rcept_no': '20250317000001', 'fiscal_year': 2024,
            'source_url': 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20250317000001',
            'section_path': ['사업의 개요'],
            'excerpt': {'before': '', 'highlight': quote, 'after': '', 'start': 0, 'end': len(quote)},
        }
        data = {
            'unknown': False, 'answer': quote, 'claims': [{'statement': quote, 'citation': proof}],
            'citations': [proof], 'comparison_status': 'partial',
            'missing_data': [f'{NAMES[right]}: 직접 답할 인용 근거가 부족합니다.'],
            'retrieval': {'returned_chunks': 2, 'top_k': 10, 'per_company': [
                {'company_id': left, 'company_name': NAMES[left], 'returned_chunks': 1},
                {'company_id': right, 'company_name': NAMES[right], 'returned_chunks': 1},
            ]}, 'cache_hit': False,
        }
    else:
        raise AssertionError(f'Unexpected API: {request.method} {path}')
    route.fulfill(status=200, content_type='application/json', body=json.dumps(data, ensure_ascii=False))


def company(pk):
    return {'id': pk, 'name': NAMES[pk], 'corp_code': str(pk).zfill(8),
            'stock_code': '', 'profile': {}, 'collected_years': [2024], 'available_years': [],
            'industry_name': '기계', 'analysis_status': 'data_pending'}


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', headless=True,
    )
    for width in (1365, 390):
        page = browser.new_page(viewport={'width': width, 'height': 950})
        page.on('pageerror', lambda error: ERRORS.append(str(error)))
        page.route('**/api/**', respond)
        page.goto('http://127.0.0.1:5177/tests/comparison-rag/index.html')
        page.get_by_role('heading', name='두 기업 비교 · 공시 근거 AI 채팅').wait_for()
        assert '등록 기업' in page.locator('.chat-context').inner_text()
        assert '분석 기업' in page.locator('.chat-context').inner_text()
        assert page.locator('.scope-mode-badge').inner_text() == '두 기업 비교'
        assert page.locator('.scope-company').count() == 2
        assert page.locator('.scope-company').nth(0).inner_text() == '우리 기업 · 비교 기준\n등록 기업'
        assert page.locator('.scope-company').nth(1).inner_text() == '분석 대상 기업\n분석 기업'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('.year-picker summary').inner_text() == '사업연도 2024'
        assert page.locator('input[type=date]').input_value() == '2025-12-31'
        page.get_by_role('button', name='두 기업의 주요 사업을 공시 근거로 비교해 주세요.').click()
        assert not POSTS  # Selecting a suggestion must not call AI.
        page.locator('.chat-consent input').check()
        page.get_by_role('button', name='보내기', exact=True).click()
        page.get_by_text('분석 기업: 직접 답할 인용 근거가 부족합니다.', exact=True).wait_for()
        assert POSTS[-1]['company_id'] == 1 and POSTS[-1]['peer_id'] == 2
        assert POSTS[-1]['years'] == [2024] and POSTS[-1]['as_of'] == '2025-12-31'
        page.locator('.answer-sources summary').click()
        assert '등록 기업 · 2024년 공시' in page.locator('.source-title').inner_text()
        assert '등록 기업: 관련 발췌 1개' in page.locator('.conversation').inner_text()
        assert '분석 기업: 관련 발췌 1개' in page.locator('.conversation').inner_text()
        page.get_by_role('button', name='비교 기업 변경', exact=True).click()
        page.wait_for_function("document.querySelector('.chat-context')?.innerText.includes('새 분석 기업')")
        assert page.locator('.chat-message').count() == 0
        assert not page.locator('.chat-consent input').is_checked()
        page.get_by_role('button', name='등록 기업 자동 연결', exact=True).click()
        page.wait_for_function("document.querySelectorAll('.scope-company')[1]?.innerText.includes('분석 기업') && !document.querySelectorAll('.scope-company')[1]?.innerText.includes('새 분석 기업')")
        assert '등록 기업' in page.locator('.chat-context').inner_text()
        assert page.locator('.chat-message').count() == 0
        page.get_by_role('button', name='단일 기업 검증', exact=True).click()
        page.get_by_role('heading', name='단일 기업 조회 · 공시 근거 AI 채팅').wait_for()
        assert page.locator('.scope-mode-badge').inner_text() == '단일 기업 조회'
        assert page.locator('.scope-company').count() == 1
        assert '한 곳' in page.locator('.scope-mode-line').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.close()
        POSTS.clear()
    # Reproduce the real detail page: selecting both cards must update the
    # sibling chat before any comparison/AI strategy request has been made.
    for width in (1365, 390):
        page = browser.new_page(viewport={'width': width, 'height': 950})
        page.on('pageerror', lambda error: ERRORS.append(str(error)))
        page.route('**/api/**', respond)
        page.goto('http://127.0.0.1:5177/companies/3')
        page.set_default_timeout(10000)
        page.get_by_role('tab', name='우리 회사와 비교', exact=True).click()
        page.get_by_role('heading', name='단일 기업 조회 · 공시 근거 AI 채팅').wait_for()
        page.locator('#dart-peer-search').fill('분석 기업')
        page.locator('#dart-peer-search').press('Enter')
        page.get_by_role('button', name='분석 기업, 비교 기업으로 선택', exact=True).click()
        page.wait_for_function("document.querySelectorAll('.scope-company')[1]?.innerText === '분석 대상 기업\\n분석 기업'")
        assert page.locator('.scope-company').first.inner_text() == '우리 기업 · 비교 기준\n새 분석 기업'
        assert any(path == '/api/radar/company-chat/' and params.get('company_id') == ['3']
                   and params.get('peer_id') == ['2'] for path, params in REQUESTS)
        page.locator('#dart-primary-search').fill('등록 기업')
        page.locator('#dart-primary-search').press('Enter')
        page.get_by_role('button', name='등록 기업, 내 기업으로 선택', exact=True).click()
        page.wait_for_function("document.querySelectorAll('.scope-company')[0]?.innerText === '우리 기업 · 비교 기준\\n등록 기업'")
        assert page.locator('.scope-mode-badge').inner_text() == '두 기업 비교'
        assert page.locator('.scope-company').first.inner_text() == '우리 기업 · 비교 기준\n등록 기업'
        assert page.locator('.scope-company').nth(1).inner_text() == '분석 대상 기업\n분석 기업'
        assert any(path == '/api/radar/company-chat/' and params.get('company_id') == ['1']
                   and params.get('peer_id') == ['2'] for path, params in REQUESTS)
        page.locator('.chat-consent input').check()
        page.locator('.chat-footer textarea').fill('두 기업의 주요 사업을 비교해 주세요.')
        page.get_by_role('button', name='보내기', exact=True).click()
        page.get_by_text('분석 기업: 직접 답할 인용 근거가 부족합니다.', exact=True).wait_for()
        assert POSTS[-1]['company_id'] == 1 and POSTS[-1]['peer_id'] == 2
        assert not any(path == '/api/companies/compare/' for path, params in REQUESTS)
        assert page.locator('.scope-company').count() == 2
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.close()
        POSTS.clear()
    browser.close()

assert not ERRORS, ERRORS
print('PASS: desktop/mobile pair display and real detail-page company selection -> two-company chat POST before comparison execution; no external AI calls')
