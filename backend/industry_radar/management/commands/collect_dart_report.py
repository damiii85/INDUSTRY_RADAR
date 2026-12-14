"""Download one company's annual report and register its provenance."""

from datetime import datetime
import os
import re

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, OperationalError
from django.utils import timezone

from industry_radar.services import DartClient, DartError, collect_annual_report


class Command(BaseCommand):
    help = '기업 1개와 지정 사업연도의 최신 사업보고서 원문을 저장합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--corp-code', required=True)
        parser.add_argument('--year', required=True, type=int)
        parser.add_argument('--start', help='접수일 검색 시작 YYYYMMDD')
        parser.add_argument('--end', help='접수일 검색 종료 YYYYMMDD')

    def handle(self, *args, **options):
        code, year = options['corp_code'], options['year']
        if not re.fullmatch(r'\d{8}', code) or not 1900 <= year <= 9998:
            raise CommandError('8자리 corp-code와 유효한 사업연도를 입력하세요.')
        start = options['start'] or f'{year}0101'
        end = options['end'] or timezone.localdate().strftime('%Y%m%d')
        try:
            for value in (start, end):
                if not re.fullmatch(r'\d{8}', value):
                    raise ValueError
                datetime.strptime(value, '%Y%m%d')
            if start > end:
                raise ValueError
        except ValueError:
            raise CommandError('접수일 범위가 올바르지 않습니다.') from None
        key = os.getenv('DART_API_KEY', '').strip()
        if not key or key == 'change-me':
            raise CommandError('루트 .env에 DART_API_KEY를 설정하세요.')
        try:
            connection.ensure_connection()
        except OperationalError:
            raise CommandError('DB 연결 실패: Docker DB와 연결 설정을 확인하세요.') from None
        try:
            company, report, created = collect_annual_report(
                DartClient(key), code, year, start, end,
            )
        except DartError as error:
            raise CommandError(str(error)) from None
        result = 'created' if created else 'unchanged'
        self.stdout.write(self.style.SUCCESS(
            f'{result}: {company.name} {year} {report.rcept_no}'
        ))
