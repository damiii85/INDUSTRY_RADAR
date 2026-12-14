"""Collect one annual report without interpreting its business content."""

import calendar
from datetime import date, datetime, time
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from lxml import etree
import requests

from companies.models import Company
from .models import BusinessReport


class DartError(Exception):
    """Only safe codes; never expose requests exceptions containing API keys."""


class DartClient:
    def __init__(self, key):
        self.key = key

    def get(self, endpoint, params, binary=False):
        try:
            with requests.get(
                'https://opendart.fss.or.kr/api/' + endpoint,
                params={**params, 'crtfc_key': self.key},
                timeout=(10, 90), stream=True, allow_redirects=False,
            ) as response:
                if response.status_code != 200:
                    raise DartError(f'DART_HTTP_{response.status_code}')
                body = bytearray()
                for chunk in response.iter_content(65536):
                    body.extend(chunk)
                    if len(body) > 80 * 1024 * 1024:
                        raise DartError('DART_RESPONSE_TOO_LARGE')
        except requests.RequestException:
            raise DartError('DART_NETWORK_FAILURE') from None
        if binary and zipfile.is_zipfile(io.BytesIO(body)):
            validate_archive(body)
            return bytes(body)
        try:
            data = json.loads(body)
            status = data['status']
        except (ValueError, KeyError, TypeError):
            # document.xml returns XML on API errors. Forbid DTD/entities.
            check = bytes(body).replace(b'\x00', b'').upper()
            if b'<!DOCTYPE' in check or b'<!ENTITY' in check:
                raise DartError('DART_UNSAFE_XML') from None
            try:
                root = etree.fromstring(bytes(body), etree.XMLParser(
                    resolve_entities=False, no_network=True, load_dtd=False,
                ))
                status = root.findtext('status', 'UNKNOWN')
            except etree.XMLSyntaxError:
                raise DartError('DART_INVALID_RESPONSE') from None
            data = {'status': status}
        if status not in {'000', '013'} or binary:
            safe_status = status if re.fullmatch(r'\d{3}', str(status)) else 'UNKNOWN'
            raise DartError(f'DART_{safe_status}')
        return data

    def filings(self, corp_code, start, end):
        rows = []
        for page in range(1, 101):
            data = self.get('list.json', {
                'corp_code': corp_code, 'bgn_de': start, 'end_de': end,
                'pblntf_detail_ty': 'A001', 'last_reprt_at': 'Y',
                'page_count': 100, 'page_no': page,
            })
            if data['status'] == '013':
                return rows
            rows.extend(data.get('list', []))
            if page >= int(data.get('total_page', 1)):
                return rows
        raise DartError('DART_PAGE_LIMIT')

    def disclosure_inventory(self, corp_code, start, end, max_pages=3):
        """All types and correction history. Inventory only, not event identity."""
        if (not re.fullmatch(r'\d{8}', corp_code) or not 1 <= max_pages <= 10):
            raise DartError('DART_INVALID_INVENTORY_SCOPE')
        rows = []
        for page in range(1, max_pages + 1):
            data = self.get('list.json', {
                'corp_code': corp_code, 'bgn_de': start, 'end_de': end,
                'last_reprt_at': 'N', 'page_count': 100, 'page_no': page,
            })
            if data['status'] == '013':
                return rows
            for row in data.get('list', []):
                if row.get('corp_code') != corp_code:
                    raise DartError('DART_REPORT_COMPANY_MISMATCH')
            rows.extend(data.get('list', []))
            if page >= int(data.get('total_page', 1)):
                return rows
        # Never silently present a truncated inventory as complete.
        raise DartError('DART_INVENTORY_PAGE_LIMIT')


def validate_archive(content):
    """Inspect ZIP metadata without extracting untrusted files."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if not members or len(members) > 200:
                raise DartError('DART_ZIP_MEMBER_LIMIT')
            if sum(item.file_size for item in members) > 300 * 1024 * 1024:
                raise DartError('DART_ZIP_SIZE_LIMIT')
            for item in members:
                path = PurePosixPath(item.filename.replace('\\', '/'))
                if path.is_absolute() or '..' in path.parts or ':' in item.filename:
                    raise DartError('DART_ZIP_UNSAFE_PATH')
    except zipfile.BadZipFile:
        raise DartError('DART_INVALID_ZIP') from None


def report_period(name):
    match = re.search(r'사업보고서\s*\((\d{4})\.(\d{2})\)', name)
    if not match:
        return None
    year, month = map(int, match.groups())
    try:
        return date(year, month, calendar.monthrange(year, month)[1])
    except (ValueError, calendar.IllegalMonthError):
        raise DartError('DART_INVALID_REPORT_PERIOD') from None


def collect_annual_report(client, corp_code, fiscal_year, start, end):
    if not re.fullmatch(r'\d{8}', corp_code):
        raise DartError('DART_INVALID_CORP_CODE')
    profile = client.get('company.json', {'corp_code': corp_code})
    if profile.get('corp_code') != corp_code or not profile.get('corp_name'):
        raise DartError('DART_COMPANY_MISMATCH')
    candidates = []
    for row in client.filings(corp_code, start, end):
        period = report_period(row.get('report_nm', ''))
        if period and period.year == fiscal_year:
            if row.get('corp_code') != corp_code:
                raise DartError('DART_REPORT_COMPANY_MISMATCH')
            candidates.append((row, period))
    if not candidates:
        raise DartError('DART_ANNUAL_REPORT_NOT_FOUND')
    # Different closing months require explicit review rather than guessing.
    if len({period for _, period in candidates}) != 1:
        raise DartError('DART_AMBIGUOUS_REPORT_PERIOD')
    row, period = max(candidates, key=lambda item: item[0]['rcept_no'])
    receipt = row['rcept_no']
    if not re.fullmatch(r'\d{14}', receipt):
        raise DartError('DART_INVALID_RECEIPT')
    try:
        filed_date = datetime.strptime(row['rcept_dt'], '%Y%m%d').date()
    except (KeyError, ValueError):
        raise DartError('DART_INVALID_FILING_DATE') from None
    relative = Path('dart') / corp_code / f'{receipt}.zip'
    path = settings.BASE_DIR.parent / 'data' / 'raw' / relative
    content = client.get('document.xml', {'rcept_no': receipt}, binary=True)
    digest = hashlib.sha256(content).hexdigest()
    existing = BusinessReport.objects.filter(rcept_no=receipt).first()
    if existing and existing.raw_sha256 != digest:
        raise DartError('DART_RECEIPT_CONTENT_CHANGED_REVIEW_REQUIRED')
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation preserves previously downloaded source documents.
    try:
        with path.open('xb') as output:
            output.write(content)
    except FileExistsError:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise DartError('DART_RAW_CONTENT_CHANGED_REVIEW_REQUIRED') from None
    with transaction.atomic():
        company, _ = Company.objects.get_or_create(
            corp_code=corp_code, defaults={'name': profile['corp_name']},
        )
        company = Company.objects.select_for_update().get(pk=company.pk)
        company.name = profile['corp_name']
        company.stock_code = profile.get('stock_code', '')
        company.industry_code = profile.get('induty_code', '')
        company.profile = profile
        company.profile_fetched_at = timezone.now()
        company.save()
        current = BusinessReport.objects.filter(
            company=company, fiscal_year=fiscal_year,
            report_type='A001', is_current=True,
        ).first()
        if current and current.rcept_no > receipt:
            raise DartError('DART_OLDER_REPORT_REVIEW_REQUIRED')
        existing = BusinessReport.objects.filter(rcept_no=receipt).first()
        if existing:
            if existing.company_id != company.pk or existing.fiscal_year != fiscal_year:
                raise DartError('DART_RECEIPT_METADATA_MISMATCH')
            if existing.raw_sha256 != digest:
                raise DartError('DART_RECEIPT_CONTENT_CHANGED_REVIEW_REQUIRED')
            return company, existing, False
        if current:
            current.is_current = False
            current.save(update_fields=['is_current'])
        report = BusinessReport.objects.create(
            company=company, fiscal_year=fiscal_year, period_end=period,
            report_type='A001', rcept_no=receipt,
            filed_at=timezone.make_aware(datetime.combine(filed_date, time.min)),
            filed_at_precision='date', report_name=row['report_nm'],
            is_correction='정정' in row['report_nm'], supersedes=current,
            raw_path=relative.as_posix(), raw_sha256=digest,
            source_url=f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
        )
        return company, report, True
