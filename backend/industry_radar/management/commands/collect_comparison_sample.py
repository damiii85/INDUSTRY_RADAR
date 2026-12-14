"""Bounded, resumable comparison sample; never invokes AI or grants approval."""

import json

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from industry_radar.models import BusinessReport


TARGETS = (
    ('00164788', '현대모비스'),
    ('00106623', '현대위아'),
)
YEARS = (2023, 2024, 2025)


class Command(BaseCommand):
    help = '비교 표본 2개사·6개 보고서 계획을 표시합니다. --collect로 수집·파싱합니다. AI 호출 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--collect', action='store_true')

    def handle(self, *args, **options):
        results = []
        for code, name in TARGETS:
            for year in YEARS:
                row = {'corp_code': code, 'company': name, 'year': year}
                if not options['collect']:
                    row['status'] = 'planned'
                else:
                    try:
                        # Always refresh filing selection: a new correction may exist.
                        call_command('collect_dart_report', corp_code=code, year=year,
                                     stdout=self.stderr)
                        report = BusinessReport.objects.get(
                            company__corp_code=code, fiscal_year=year,
                            report_type='A001', is_current=True,
                        )
                        call_command('parse_dart_report', receipt=report.rcept_no,
                                     stdout=self.stderr)
                        row.update(status='parsed', receipt=report.rcept_no)
                    except CommandError as error:
                        # Existing commands only expose safe errors, never request URLs or keys.
                        row['status'] = 'failed'
                        row['error'] = str(error)
                    except BusinessReport.DoesNotExist:
                        row.update(status='failed', error='CURRENT_REPORT_NOT_FOUND')
                results.append(row)
        self.stdout.write(json.dumps({'ai_calls': 0, 'approved': 0, 'reports': results},
                                     ensure_ascii=False, indent=2))
        if any(row['status'] == 'failed' for row in results):
            raise CommandError('SAMPLE_INCOMPLETE: inspect individual collection commands; no automatic retry.')
