"""Bounded inventory of additional filings; titles are review hints only."""

from datetime import datetime
import json
import os
import re

from django.core.management.base import BaseCommand, CommandError

from industry_radar.services import DartClient, DartError


TERMS = ('분기보고서', '반기보고서', '사업보고서', '공급계약', '단일판매', '시설투자',
         '타법인', '영업양수', '영업양도', '사업목적', '정관', '계약해지', '계약 해지',
         '영업정지', '사업중단', '사업 중단', '합병', '정정')


class Command(BaseCommand):
    help = '추가 공시·정정 이력을 목록에서 발견합니다. 원문·사건 확정·AI 분석·DB 저장은 하지 않습니다.'

    def add_arguments(self, parser):
        parser.add_argument('--corp-code', required=True)
        parser.add_argument('--start', required=True)
        parser.add_argument('--end', required=True)
        parser.add_argument('--max-pages', type=int, default=3)

    def handle(self, *args, **options):
        try:
            for name in ('start', 'end'):
                if not re.fullmatch(r'\d{8}', options[name]):
                    raise ValueError
                datetime.strptime(options[name], '%Y%m%d')
            if options['start'] > options['end']:
                raise ValueError
        except ValueError:
            raise CommandError('DART_INVALID_DATE_RANGE') from None
        key = os.getenv('DART_API_KEY', '').strip()
        if not key or key == 'change-me':
            raise CommandError('DART_KEY_NOT_CONFIGURED')
        try:
            rows = DartClient(key).disclosure_inventory(
                options['corp_code'], options['start'], options['end'], options['max_pages'],
            )
        except DartError as error:
            raise CommandError(str(error)) from None
        results = []
        for row in rows:
            title = row.get('report_nm', '')
            receipt = row.get('rcept_no', '')
            if not re.fullmatch(r'\d{14}', receipt):
                raise CommandError('DART_INVALID_RECEIPT')
            if not any(term in title for term in TERMS):
                continue
            results.append({'receipt': receipt, 'title': title, 'filed_date': row.get('rcept_dt'),
                            'source_url': f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',
                            'correction_hint': '정정' in title, 'supersedes_receipt': None,
                            'event_review_required': True})
        self.stdout.write(json.dumps({'scanned': len(rows), 'results': results,
                                     'ai_calls': 0, 'saved_to_db': False}, ensure_ascii=False, indent=2))
