"""Small additional-filing bundles, staged separately from annual-report tables."""

from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from django.conf import settings

from .services import DartError, validate_archive


# Verified official DS005 guides; do not derive endpoint names from titles.
STRUCTURED_APIS = {
    'business_acquisition': 'bsnInhDecsn.json',
    'business_transfer': 'bsnTrfDecsn.json',
    'equity_acquisition': 'otcprStkInvscrInhDecsn.json',
}


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8')


def store_source(relative, content):
    root = settings.BASE_DIR.parent / 'data' / 'raw' / 'additional_disclosures'
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(content).hexdigest()
    try:
        with path.open('xb') as output:
            output.write(content)
    except FileExistsError:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise DartError('DART_STAGED_SOURCE_CHANGED') from None
    return {'path': path.relative_to(settings.BASE_DIR.parent).as_posix(), 'sha256': digest}


def collect_bundle(client, corp_code, start, end, receipts, structured_kinds):
    if (not re.fullmatch(r'\d{8}', corp_code) or len(receipts) > 3
            or len(set(receipts)) != len(receipts)
            or any(not re.fullmatch(r'\d{14}', receipt) for receipt in receipts)
            or any(kind not in STRUCTURED_APIS for kind in structured_kinds)
            or len(set(structured_kinds)) != len(structured_kinds)
            or not (receipts or structured_kinds)):
        raise DartError('DART_INVALID_BUNDLE_SCOPE')
    try:
        for value in (start, end):
            if not re.fullmatch(r'\d{8}', value):
                raise ValueError
            datetime.strptime(value, '%Y%m%d')
        if start > end:
            raise ValueError
    except ValueError:
        raise DartError('DART_INVALID_DATE_RANGE') from None
    inventory = client.disclosure_inventory(corp_code, start, end, max_pages=3)
    if any(not isinstance(row, dict) or row.get('corp_code') != corp_code
           or not re.fullmatch(r'\d{14}', str(row.get('rcept_no', '')))
           for row in inventory):
        raise DartError('DART_INVALID_INVENTORY_METADATA')
    if len({row['rcept_no'] for row in inventory}) != len(inventory):
        raise DartError('DART_DUPLICATE_INVENTORY_RECEIPT')
    indexed = {row['rcept_no']: row for row in inventory}
    if any(receipt not in indexed for receipt in receipts):
        raise DartError('DART_RECEIPT_OUTSIDE_INVENTORY')
    body = json_bytes(inventory)
    inventory_source = store_source(
        Path(corp_code) / f'inventory-{start}-{end}-{hashlib.sha256(body).hexdigest()[:16]}.json', body,
    )
    result = {'corp_code': corp_code, 'start': start, 'end': end,
              'inventory_count': len(inventory), 'inventory_source': inventory_source,
              'documents': [], 'structured': [], 'errors': [],
              'saved_to_db': False, 'ai_calls': 0, 'version_resolution': 'review_required'}
    for receipt in receipts:
        try:
            content = client.get('document.xml', {'rcept_no': receipt}, binary=True)
            validate_archive(content)
            source = store_source(Path(corp_code) / f'{receipt}.zip', content)
            row = indexed[receipt]
            result['documents'].append({
                'receipt': receipt, 'title': row.get('report_nm'), 'filed_date': row.get('rcept_dt'),
                'source_url': f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
                'correction_hint': '정정' in row.get('report_nm', ''),
                'supersedes_receipt': None, **source,
            })
        except DartError as error:
            result['errors'].append({'receipt': receipt, 'code': str(error)})
    for kind in structured_kinds:
        try:
            data = client.get(STRUCTURED_APIS[kind], {
                'corp_code': corp_code, 'bgn_de': start, 'end_de': end,
            })
            rows = data.get('list', [])
            if any(row.get('corp_code') != corp_code for row in rows):
                raise DartError('DART_REPORT_COMPANY_MISMATCH')
            raw = json_bytes(data)
            source = store_source(Path(corp_code) /
                                  f'{kind}-{start}-{end}-{hashlib.sha256(raw).hexdigest()[:16]}.json', raw)
            result['structured'].append({'kind': kind, 'count': len(rows), 'status': data['status'], **source})
        except DartError as error:
            result['errors'].append({'kind': kind, 'code': str(error)})
    raw = json_bytes(result)
    result['manifest'] = store_source(Path(corp_code) /
                                      f'bundle-{hashlib.sha256(raw).hexdigest()[:16]}.json', raw)
    return result
