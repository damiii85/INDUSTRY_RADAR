"""Read-only logical report and provenance audit; never treats blocks as reports."""

from collections import Counter
import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from industry_radar.models import BusinessReport, CompanySnapshot, BusinessCase, CaseObservation
from industry_radar.parsing import PARSER_VERSION, LEGACY_PARSER_VERSION
from industry_radar.rag_services import available_cases
from .collect_report_batch import read_targets


class Command(BaseCommand):
    help = '기업·연도별 논리 보고서/원문 해시/파싱/승인 건수의 읽기 전용 감사. --output은 로컬 결과 저장.'

    def add_arguments(self, parser):
        parser.add_argument('--output')
        parser.add_argument('--manifest', help='지정 후보 기업·연도만 집계')

    def handle(self, *args, **options):
        root = (settings.BASE_DIR.parent/'data/raw').resolve()
        rows, groups, companies = [], set(), set()
        reports = BusinessReport.objects.filter(
                is_current=True, is_withdrawn=False, report_type='A001',
                fiscal_year__range=(2021, 2025))
        if options['manifest']:
            try:
                plan = read_targets(options['manifest'])
            except (OSError, ValueError, KeyError, TypeError):
                raise CommandError('BATCH_INVALID_MANIFEST') from None
            reports = reports.filter(company__corp_code__in=[c['corp_code'] for c in plan['companies']],
                                     fiscal_year__in=plan['years'])
        for report in reports.select_related('company').order_by('company_id', 'fiscal_year'):
            logical = (report.company.corp_code, report.fiscal_year, report.report_type)
            duplicate = logical in groups
            groups.add(logical)
            companies.add(report.company.corp_code)
            path = (root/report.raw_path).resolve()
            intact = (path.is_relative_to(root) and path.is_file()
                      and hashlib.sha256(path.read_bytes()).hexdigest() == report.raw_sha256)
            blocks = list(report.sourceblock_set.filter(
                parser_version__in=[PARSER_VERSION, LEGACY_PARSER_VERSION]).values(
                'kind', 'text', 'text_sha256', 'review_state', 'section_path', 'parser_version'))
            selected_parser = (PARSER_VERSION if any(b['parser_version']==PARSER_VERSION for b in blocks)
                               else LEGACY_PARSER_VERSION)
            blocks = [b for b in blocks if b['parser_version']==selected_parser]
            block_hashes = bool(blocks) and all(hashlib.sha256(b['text'].encode()).hexdigest()
                                               == b['text_sha256'] for b in blocks)
            ready = [b for b in blocks if b['review_state']=='ready' and b['kind']=='paragraph']
            # Narrow, reproducible machine gate. It is not semantic approval or instructor acceptance.
            overview = any(any('사업의 개요' in part for part in b['section_path']) for b in ready)
            products = any(any('주요 제품' in part or '주요제품' in part for part in b['section_path'])
                           for b in blocks)
            listed = bool(report.company.stock_code and report.company.stock_code.strip())
            row = dict(corp_code=report.company.corp_code, company=report.company.name,
                       year=report.fiscal_year, receipt=report.rcept_no,
                       source_url=report.source_url, raw_intact=intact,
                       parser_version=selected_parser if blocks else None,
                       duplicate_logical_report=duplicate, listed_profile=listed,
                       blocks=len(blocks), ready_paragraphs=len(ready), block_hashes_valid=block_hashes,
                       business_overview=overview, product_section=products,
                       machine_usable=bool(intact and block_hashes and ready and overview and products
                                           and listed and not duplicate))
            rows.append(row)
        summary = dict(companies=len(companies), logical_reports=len(groups),
            raw_intact=sum(r['raw_intact'] for r in rows),
            parsed=sum(bool(r['blocks']) for r in rows),
            machine_usable=sum(r['machine_usable'] for r in rows),
            by_year=dict(Counter(r['year'] for r in rows)),
            approved_active_snapshots=CompanySnapshot.objects.filter(review_status='approved', is_active=True).count(),
            approved_active_cases=BusinessCase.objects.filter(review_status='approved', is_active=True).count(),
            approved_observations=CaseObservation.objects.filter(review_status='approved').count(),
            rag_cases=len(available_cases()),
            approval_counts_scope='entire_database',
            acceptance='machine gate only; semantic review and instructor acceptance are separate')
        result = dict(summary=summary, reports=rows,
                      accepted_parser_versions=[PARSER_VERSION, LEGACY_PARSER_VERSION])
        if options['output']:
            path = Path(options['output'])
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp')
            temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
            temporary.replace(path)
        self.stdout.write(json.dumps(summary, ensure_ascii=False))
