"""Collect annual statements for reports already registered in the local database."""

import json
import os

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from industry_radar.financials import collect_financial_snapshot
from industry_radar.models import BusinessReport, CompanyFinancialSnapshot
from industry_radar.report_selection import selected_report_ids
from industry_radar.services import DartClient, DartError


class Command(BaseCommand):
    help = '저장한 연간 사업보고서의 매출과 매출원가를 OpenDART에서 수집합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--from-year', type=int, default=2021)
        parser.add_argument('--to-year', type=int, default=2025)
        parser.add_argument('--stock-codes', nargs='+')
        parser.add_argument('--scope', choices=['auto', 'CFS', 'OFS'], default='auto')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        start, end = options['from_year'], options['to_year']
        if not 2015 <= start <= end <= timezone.localdate().year or end - start > 4:
            raise CommandError('FINANCIAL_INVALID_YEAR_RANGE')
        reports = BusinessReport.objects.filter(
            pk__in=selected_report_ids(timezone.localdate()),
            report_type='A001', fiscal_year__range=(start, end),
        ).select_related('company').order_by('company_id', 'fiscal_year')
        if options['stock_codes']:
            reports = reports.filter(company__stock_code__in=options['stock_codes'])
        planned = reports.count()
        if not options['apply']:
            self.stdout.write(json.dumps({'planned': planned, 'saved': False}))
            return
        key = os.getenv('DART_API_KEY', '').strip()
        if not key or key == 'change-me':
            raise CommandError('DART_KEY_NOT_CONFIGURED')

        client = DartClient(key)
        scopes = ('CFS', 'OFS') if options['scope'] == 'auto' else (options['scope'],)
        summary = {'planned': planned, 'created': 0, 'cached': 0, 'missing': 0, 'errors': []}
        for report in reports:
            try:
                for scope in scopes:
                    if CompanyFinancialSnapshot.objects.filter(report=report, scope=scope).exists():
                        summary['cached'] += 1
                        break
                    snapshot, created = collect_financial_snapshot(client, report, scope)
                    if snapshot is not None:
                        summary['created' if created else 'cached'] += 1
                        break
                else:
                    summary['missing'] += 1
            except DartError as error:
                code = str(error)
                summary['errors'].append({'receipt': report.rcept_no, 'code': code})
                if code.startswith('DART_'):
                    self.stdout.write(json.dumps(summary))
                    raise CommandError(code) from None
        self.stdout.write(json.dumps(summary))
