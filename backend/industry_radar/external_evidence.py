"""Small official-source queries. Keys never enter persisted payloads or errors."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
import re
import unicodedata

from lxml import etree
import requests

from .models import CompanyEvidenceSnapshot


KIPRIS_BASE = 'https://plus.kipris.or.kr/kipo-api/kipi/patUtiModInfoSearchSevice/'
KOSIS_URL = 'https://kosis.kr/openapi/Param/statisticsParameterData.do'
PATENT_SOURCE = 'https://plus.kipris.or.kr/portal/popup/service/DBII_000000000000001/view.do'


class ExternalDataError(Exception):
    pass


def get_body(url, params, secret):
    if not secret:
        raise ExternalDataError('EXTERNAL_KEY_MISSING')
    try:
        with requests.get(url, params=params, timeout=(5, 25), stream=True,
                          allow_redirects=False) as response:
            if response.status_code != 200:
                raise ExternalDataError(f'EXTERNAL_HTTP_{response.status_code}')
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > 2 * 1024 * 1024:
                    raise ExternalDataError('EXTERNAL_BODY_LIMIT')
    except requests.RequestException:
        raise ExternalDataError('EXTERNAL_NETWORK_FAILURE') from None
    if secret.encode() in body:
        raise ExternalDataError('EXTERNAL_SECRET_ECHO')
    return bytes(body)


def kipris_xml(operation, params):
    # Only operations verified in the official product's individual spec tables.
    if operation not in ('applicantNameSearchInfo', 'getBibliographyDetailInfoSearch'):
        raise ExternalDataError('KIPRIS_UNKNOWN_OPERATION')
    key = os.getenv('KIPRIS_API_KEY', '').strip()
    if operation == 'applicantNameSearchInfo':
        # Official operation sample uses OpenAPI/accessKey, unlike legacy bibliography.
        url = 'https://plus.kipris.or.kr/openapi/rest/patUtiModInfoSearchSevice/applicantNameSearchInfo'
        key_field = 'accessKey'
    else:
        url, key_field = KIPRIS_BASE + operation, 'ServiceKey'
    body = get_body(url, {**params, key_field: key}, key)
    check = body.replace(b'\x00', b'').upper()
    if b'<!DOCTYPE' in check or b'<!ENTITY' in check:
        raise ExternalDataError('KIPRIS_UNSAFE_XML')
    try:
        root = etree.fromstring(body, etree.XMLParser(
            resolve_entities=False, no_network=True, load_dtd=False,
        ))
    except etree.XMLSyntaxError:
        raise ExternalDataError('KIPRIS_INVALID_XML') from None
    if (etree.QName(root).localname != 'response'
            or root.findtext('.//successYN') == 'N' or root.findtext('.//resultCode') != '00'):
        raise ExternalDataError('KIPRIS_REQUEST_REJECTED')
    return root


def digits(value):
    return re.sub(r'[^0-9]', '', value or '')


def public_date(value):
    match = re.fullmatch(r'(\d{4})[-/.]?(\d{2})[-/.]?(\d{2})(?:[ T].*)?', (value or '').strip())
    value = ''.join(match.groups()) if match else ''
    try:
        return datetime.strptime(value, '%Y%m%d').date().isoformat() if len(value) == 8 else None
    except ValueError:
        return None


def collect_patents(company, limit=2):
    if not 1 <= limit <= 3:
        raise ExternalDataError('KIPRIS_SAMPLE_LIMIT')
    query_name = re.sub(r'\(주\)|주식회사|㈜', '', company.name).strip()
    root = kipris_xml('applicantNameSearchInfo', {
        'applicant': query_name, 'docsStart': 1, 'docsCount': limit,
        'patent': 'true', 'utility': 'false', 'sortSpec': 'OPD', 'descSort': 'true',
    })
    numbers = []
    count = root.findtext('.//totalSearchCount')
    nodes = root.findall('.//PatentUtilityInfo')
    if not nodes and count not in ('0', None):
        raise ExternalDataError('KIPRIS_SEARCH_SCHEMA_CHANGED')
    for item in nodes:
        number = digits(item.findtext('ApplicationNumber'))
        if len(number) == 13 and number not in numbers:
            numbers.append(number)
    results = []
    for number in numbers[:limit]:
        detail = kipris_xml('getBibliographyDetailInfoSearch', {'applicationNumber': number})
        summary = detail.find('.//biblioSummaryInfo')
        if summary is None or digits(summary.findtext('applicationNumber')) != number:
            raise ExternalDataError('KIPRIS_APPLICATION_MISMATCH')
        opened = public_date(summary.findtext('openDate'))
        if not opened:
            # Filing date alone cannot establish that the content was publicly known.
            continue
        applicants = [{'name': node.findtext('name', '')[:200],
                       'applicant_number': node.findtext('code', '')[:40]}
                      for node in detail.findall('.//applicantInfo')]
        title = summary.findtext('inventionTitle', '').strip()
        if not title or not applicants:
            continue
        results.append({
            'application_number': number, 'title': title[:500],
            'application_date': public_date(summary.findtext('applicationDate')),
            'public_date': opened, 'registration_date': public_date(summary.findtext('registerDate')),
            'current_status': summary.findtext('registerStatus', '')[:80],
            'abstract': detail.findtext('.//abstractInfo/astrtCont', '')[:4000],
            'ipc': sorted({node.text for node in detail.findall('.//ipcNumber') if node.text}),
            'applicants': applicants, 'mapping_status': 'CANDIDATE',
            'source_url': PATENT_SOURCE,
        })
    return {'query_name': query_name, 'mapping_status': 'CANDIDATE' if results else 'UNMATCHED',
            'sample_limit': limit, 'sample_count': len(results), 'patents': results,
            'score_eligible': False,
            'limitations': ['기업명 검색 표본이며 같은 법인인지 식별번호 대조가 필요합니다.',
                            '현재 권리 상태는 수집 시점 정보입니다. 과거 평가에 사용하지 않습니다.',
                            '특허는 생산능력·양산·매출의 증거가 아닙니다.']}


STAT_SCOPES = {
    'electronics_manufacturing': {
        'orgId': '101', 'tblId': 'DT_1F02001', 'objL1': '00', 'objL2': 'C26', 'itmId': 'T10',
        'label': '전국 전자부품·컴퓨터·영상·음향·통신장비 제조업 생산지수', 'unit': '2020=100',
        'limitation': '전자 관련 제조업 전체의 생산활동 지표이며 삼성전자 매출이나 특정 제품 시장 규모가 아닙니다.',
        'trend_allowed': True,
    },
    'semiconductor_manufacturing': {
        'orgId': '101', 'tblId': 'DT_1F02001', 'objL1': '00', 'objL2': 'C261', 'itmId': 'T10',
        'label': '전국 반도체 제조업 생산지수', 'unit': '2020=100',
        'limitation': '반도체 제조업 전체의 생산활동 지표이며 삼성전자 실적이나 반도체 매출액을 뜻하지 않습니다.',
        'trend_allowed': True,
    },
    'national_manufacturing': {
        'orgId': '101', 'tblId': 'DT_1F02001', 'objL1': '00', 'objL2': 'C', 'itmId': 'T10',
        'label': '전국 제조업 생산지수', 'unit': '2020=100',
        'limitation': '제조업 전체 지표이며 자동차 부품이나 특정 회사의 실적을 뜻하지 않습니다.',
        'trend_allowed': True,
    },
    'robot_parts_software': {
        'orgId': '401', 'tblId': 'DT_401001_001', 'objL1': 'A04', 'itmId': 'T001',
        'label': '로봇부품 및 소프트웨어 산업 매출', 'unit': '백만원',
        'limitation': '전국 로봇부품·소프트웨어 합계이며 로봇팔 부품만의 시장은 아닙니다. 분류 개편 검토 전 성장률 계산을 보류합니다.',
        'trend_allowed': False,
    },
}


def collect_statistic(scope):
    if scope not in STAT_SCOPES:
        raise ExternalDataError('KOSIS_UNKNOWN_SCOPE')
    config = STAT_SCOPES[scope]
    params = {k: v for k, v in config.items() if k.startswith('objL') or k in ('orgId', 'tblId', 'itmId')}
    key = os.getenv('KOSIS_API_KEY', '').strip()
    body = get_body(KOSIS_URL, {**params, 'method': 'getList', 'apiKey': key,
                               'format': 'json', 'jsonVD': 'Y', 'prdSe': 'Y',
                               'startPrdDe': '2019', 'endPrdDe': '2025'}, key)
    try:
        data = json.loads(body)
    except (ValueError, UnicodeError):
        raise ExternalDataError('KOSIS_INVALID_JSON') from None
    if not isinstance(data, list) or not data or len(data) > 7:
        raise ExternalDataError('KOSIS_NO_VALID_SERIES')
    points, units, frequencies = [], set(), set()
    for row in data:
        if not isinstance(row, dict):
            raise ExternalDataError('KOSIS_INVALID_ROW')
        if (row.get('TBL_ID') != config['tblId'] or row.get('ORG_ID') != config['orgId']
                or row.get('ITM_ID') != config['itmId']
                or any(row.get('C' + k[4:]) != v for k, v in params.items() if k.startswith('objL'))):
            raise ExternalDataError('KOSIS_SERIES_SCOPE_MISMATCH')
        year = str(row.get('PRD_DE', ''))
        if not re.fullmatch(r'20\d{2}', year) or not 2019 <= int(year) <= 2025:
            raise ExternalDataError('KOSIS_PERIOD_MISMATCH')
        try:
            value = Decimal(str(row.get('DT', '')).replace(',', ''))
            if not value.is_finite() or value < 0:
                raise InvalidOperation
        except InvalidOperation:
            raise ExternalDataError('KOSIS_VALUE_UNAVAILABLE') from None
        unit = row.get('UNIT_NM', '')
        if (not isinstance(unit, str)
                or config['unit'] not in unicodedata.normalize('NFKC', unit).replace(' ', '')):
            raise ExternalDataError('KOSIS_UNIT_MISMATCH')
        units.add(unit)
        frequencies.add(row.get('PRD_SE'))
        points.append({'year': int(year), 'value': str(value), 'unit': unit,
                       'updated_at': row.get('LST_CHN_DE')})
    if (len({p['year'] for p in points}) != len(points) or len(units) != 1
            or len(frequencies) != 1 or not frequencies.issubset({'A', 'Y'})):
        raise ExternalDataError('KOSIS_INCOMPARABLE_SERIES')
    points.sort(key=lambda p: p['year'])
    change = None
    if config['trend_allowed'] and len(points) >= 2:
        before, after = points[-2:]
        if after['year'] == before['year'] + 1 and Decimal(before['value']) > 0:
            change = str(((Decimal(after['value']) / Decimal(before['value']) - 1) * 100).quantize(Decimal('0.01')))
    return {'scope': scope, 'label': config['label'], 'org_id': config['orgId'],
            'table_id': config['tblId'], 'item_id': config['itmId'],
            'source_url': f'https://kosis.kr/statHtml/statHtml.do?orgId={config["orgId"]}&tblId={config["tblId"]}',
            'points': points, 'latest_yoy_percent': change,
            'comparison_status': 'same_series' if config['trend_allowed'] else 'classification_review_required',
            'scope_status': 'REFERENCE', 'limitations': [config['limitation'],
                '현재 조회한 개정값이며 과거 시점의 공개값으로 사용하지 않습니다.'], 'score_eligible': False}


def save_snapshot(company, provider, scope_key, payload):
    # Defensive final check: neither caller nor provider may persist configured keys.
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    for name in ('KIPRIS_API_KEY', 'KOSIS_API_KEY'):
        secret = os.getenv(name, '').strip()
        if secret and secret in serialized:
            raise ExternalDataError('EXTERNAL_SECRET_ECHO')
    signature = hashlib.sha256(serialized.encode()).hexdigest()
    return CompanyEvidenceSnapshot.objects.get_or_create(
        company=company, provider=provider, scope_key=scope_key, content_hash=signature,
        defaults={'payload': payload},
    )
