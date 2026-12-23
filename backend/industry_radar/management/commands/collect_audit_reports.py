"""Collect standalone audited statements with strict source validation."""

from datetime import date, datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import zipfile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from companies.models import Company
from industry_radar.financials import amount, financial_hash
from industry_radar.models import BusinessReport, CompanyFinancialSnapshot, SourceBlock
from industry_radar.parsing import legacy_xml_bytes, parse_xml, tag, text_of
from industry_radar.services import DartClient, DartError


class Command(BaseCommand):
    help = '비상장 기업의 별도 감사보고서 원문·매출·매출원가를 수집합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--corp-code', required=True)
        parser.add_argument('--research-from-stored', action='store_true',
                            help='기존 감사보고서 ZIP에서 경상연구개발비만 검증합니다. 외부 API를 호출하지 않습니다.')
        parser.add_argument('--apply', action='store_true', help='검증된 연구개발비와 표 출처를 추가 저장합니다.')

    def handle(self, *args, **options):
        company = Company.objects.get(corp_code=options['corp_code'])
        if options['research_from_stored']:
            from industry_radar.audit_operating import audit_research_source, save_audit_research
            reports = BusinessReport.objects.filter(
                company=company, report_type='AUDIT', is_current=True, is_withdrawn=False,
            ).select_related('company').order_by('fiscal_year')
            for report in reports:
                try:
                    blocks, manifest = audit_research_source(report)
                    created = save_audit_research(report, blocks, manifest) if options['apply'] else 0
                except DartError as error:
                    raise CommandError(str(error)) from None
                self.stdout.write(json.dumps({'receipt': report.rcept_no, 'year': report.fiscal_year,
                                               'checked': 1, 'created': created,
                                               'saved': options['apply']}, ensure_ascii=False))
            return
        client = DartClient(os.environ['DART_API_KEY'])
        data = client.get('list.json', {
            'corp_code': company.corp_code, 'bgn_de': '20210101',
            'end_de': timezone.localdate().strftime('%Y%m%d'), 'page_count': 100,
            'page_no': 1, 'last_reprt_at': 'Y',
        })
        if int(data.get('total_page', 0)) > 1:
            raise CommandError('AUDIT_LIST_PAGE_LIMIT')
        for filing in data.get('list', []):
            match = re.fullmatch(r'감사보고서 \((202[1-5])\.12\)', filing.get('report_nm', ''))
            if not match:
                continue
            year = int(match[1])
            try:
                self.collect(client, company, filing, year)
            except DartError as error:
                raise CommandError(str(error)) from None

    def collect(self, client, company, filing, year):
        receipt = filing['rcept_no']
        relative = Path('dart') / company.corp_code / f'{receipt}.zip'
        path = settings.BASE_DIR.parent / 'data/raw' / relative
        if path.exists():
            raw = path.read_bytes()
        else:
            raw = client.get('document.xml', {'rcept_no': receipt}, binary=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(raw)
        digest = hashlib.sha256(raw).hexdigest()
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            xml_names = [name for name in archive.namelist() if name.lower().endswith('.xml')]
            if len(xml_names) != 1:
                raise DartError('AUDIT_DOCUMENT_AMBIGUOUS')
            content = archive.read(xml_names[0])
            try:
                tree, diagnostics = parse_xml(content)
            except DartError as error:
                if str(error) != 'PARSER_UNSUPPORTED_ENCODING':
                    raise
                content, _, _ = legacy_xml_bytes(content)
                tree, diagnostics = parse_xml(content)
        if diagnostics['mode'] != 'strict':
            raise DartError('AUDIT_REQUIRES_STRICT_XML')
        accounts = {}
        table = None
        for element in tree.iter():
            if tag(element) != 'TABLE':
                continue
            found = {}
            for row in element.iter('TR'):
                cells = list(row)
                if not cells:
                    continue
                key = {'12100000010000': 'revenue', '12200000010000': 'cost_of_sales'}.get(cells[0].get('ACODE'))
                if key is None:
                    continue
                values = [text_of(cell) for cell in cells[1:] if text_of(cell)]
                if len(values) != 2 or key in found:
                    raise DartError('AUDIT_AMBIGUOUS_ACCOUNT')
                found[key] = {'current': amount(values[0]), 'previous': amount(values[1]),
                              'account_id': cells[0].get('ACODE'), 'statement': 'audit_income_statement'}
            if len(found) == 2:
                context = text_of(element.getprevious())
                if ('단위 : 원' not in context or str(year) not in context
                        or str(year - 1) not in context or company.name.replace(' 유한회사', '') not in context):
                    raise DartError('AUDIT_PERIOD_OR_UNIT_UNVERIFIED')
                if accounts:
                    raise DartError('AUDIT_AMBIGUOUS_STATEMENT')
                accounts, table = found, element
        if len(accounts) != 2:
            raise DartError('AUDIT_STATEMENT_NOT_FOUND')
        version = 'audit-xml-v1'
        with transaction.atomic():
            report, _ = BusinessReport.objects.get_or_create(rcept_no=receipt, defaults={
                'company': company, 'fiscal_year': year, 'period_end': date(year, 12, 31),
                'report_type': 'AUDIT', 'filed_at': timezone.make_aware(datetime.strptime(filing['rcept_dt'], '%Y%m%d')),
                'filed_at_precision': 'date', 'report_name': filing['report_nm'],
                'raw_path': relative.as_posix(), 'raw_sha256': digest,
                'source_url': f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
                'active_parser_version': version,
            })
            if report.raw_sha256 != digest or report.company_id != company.pk:
                raise DartError('AUDIT_SOURCE_CHANGED')
            overview = next((text_of(e) for e in tree.iter('P') if '1. 회사의 개요' in text_of(e)), None)
            if overview:
                text = overview.split('2. 재무제표')[0]
                SourceBlock.objects.get_or_create(report=report, parser_version=version, block_key='audit-overview', defaults={
                    'order': 0, 'kind': 'paragraph', 'section_path': ['감사보고서', '사업의 개요'],
                    'text': text, 'text_sha256': hashlib.sha256(text.encode()).hexdigest(), 'review_state': 'ready',
                })
            payload = {'currency': 'KRW', 'accounts': accounts}
            snapshot, created = CompanyFinancialSnapshot.objects.get_or_create(report=report, scope='OFS', defaults={
                **payload, 'source_hash': financial_hash(payload),
            })
            if snapshot.source_hash != financial_hash(payload):
                raise DartError('AUDIT_FINANCIAL_CHANGED')
        self.stdout.write(json.dumps({'receipt': receipt, 'year': year, 'created': created, 'source_type': 'audit'}))
