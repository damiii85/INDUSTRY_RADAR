"""Read-only Django shell script; run from the repository root."""
import json
from pathlib import Path
from django.test import override_settings
from rest_framework.test import APIClient
from companies.serializers import CompanySerializer
from companies.services import company_queryset

out = Path('data/processed/public-discovery')
out.mkdir(parents=True, exist_ok=True)
queries = ['삼성전자', '하이닉스', '삼성SDI', '롯데에너지머티리얼즈', '현대자동차', '현대모비스',
           '로보티즈', '두산로보틱스', '삼성중공업', '현대미포', '삼성바이오로직스', '셀트리온']
checks = []
with override_settings(ALLOWED_HOSTS=['testserver', 'localhost']):
    client = APIClient()
    rows = []
    page = 1
    while True:
        response = client.get('/api/companies/', {'page': page, 'page_size': 50, 'has_reports': True})
        assert response.status_code == 200
        rows.extend(response.data['results'])
        filters = response.data['filters']
        if not response.data['next']:
            break
        page += 1
    # Representative public catalog slice: collected companies plus uncollected
    # records. Avoid thousands of full-catalog requests just to build fixtures.
    rows.extend(CompanySerializer(company_queryset().filter(has_current_report=False)[:20], many=True).data)
    for query in queries:
        response = client.get('/api/companies/', {'q': query})
        assert response.status_code == 200 and response.data['count'] > 0, query
        checks.append({'query': query, 'count': response.data['count'], 'status': 200})
    selected = next(row for row in rows if '현대자동차' in row['name'])
    company_id = selected['id']
    detail = client.get(f'/api/companies/{company_id}/')
    reports = client.get(f'/api/companies/{company_id}/reports/', {'page_size': 50})
    assert detail.status_code == reports.status_code == 200
    assert any(row['business_overview'] for row in reports.data['results'])
    for path in ('/api/benchmark/me/analysis/', '/api/benchmark/me/recommendations/', '/api/radar/chat/'):
        response = client.post(path, {}, format='json')
        assert response.status_code in (401, 403), (path, response.status_code)
        checks.append({'path': path, 'anonymous_post': response.status_code})
    fixtures = {'companies': rows, 'filters': filters, 'company_id': company_id,
                'detail': detail.data, 'reports': reports.data,
                'research': client.get(f'/api/companies/{company_id}/research-evidence/').data,
                'revenue': client.get(f'/api/companies/{company_id}/revenue-structures/').data}
    fixtures['historical'] = {}
    for query, count in [('삼성중공업', 2), ('삼성SDI', 1), ('삼성전자', 2)]:
        company = next(row for row in rows if query in row['name'])
        prefix = f"/api/companies/{company['id']}/"
        historical = {key: client.get(prefix + suffix).data for key, suffix in
                      [('detail', ''), ('reports', 'reports/?page_size=50'),
                       ('revenue', 'revenue-structures/'), ('research', 'research-evidence/')]}
        assert len(historical['revenue']['results']) == count
        fixtures['historical'][str(company['id'])] = historical
    fixtures['research_only'] = {}
    company = next(row for row in rows if '하이닉스' in row['name'])
    prefix = f"/api/companies/{company['id']}/"
    fixtures['research_only'][str(company['id'])] = {key: client.get(prefix + suffix).data for key, suffix in
        [('detail', ''), ('reports', 'reports/?page_size=50'), ('revenue', 'revenue-structures/'), ('research', 'research-evidence/')]}
(out / 'fixtures.json').write_text(json.dumps(fixtures, ensure_ascii=False, default=str), encoding='utf-8')
(out / 'api-check.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'anonymous_catalog': len(rows), 'topic_queries': len(queries),
                  'detail_and_overview': '200 OK', 'protected_post_checks': 3}, ensure_ascii=False))
