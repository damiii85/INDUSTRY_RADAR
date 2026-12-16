"""Reproduce only the public reports referenced by the reviewed selection."""

from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from industry_radar.models import BusinessReport
from industry_radar.parsing import parse_report
from industry_radar.services import DartError


def read_source_plan(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if (data['version'] != 'reviewed-sources-v1'
            or not 1 <= len(data['reports']) <= 40
            or not re.fullmatch(r'\d{8}', data['as_of'])):
        raise ValueError('scope')
    datetime.strptime(data['as_of'], '%Y%m%d')
    groups, receipts = set(), set()
    for row in data['reports']:
        group = (row['corp_code'], row['year'])
        if (not re.fullmatch(r'\d{8}', row['corp_code'])
                or type(row['year']) is not int
                or not 2021 <= row['year'] <= 2025
                or not re.fullmatch(r'\d{14}', row['receipt'])
                or not re.fullmatch(r'[0-9a-f]{64}', row['raw_sha256'])
                or group in groups or row['receipt'] in receipts):
            raise ValueError('source')
        groups.add(group)
        receipts.add(row['receipt'])
    return data


def intact_source(report, expected):
    root = (settings.BASE_DIR.parent / 'data/raw').resolve()
    path = (root / report.raw_path).resolve()
    return (path.is_relative_to(root) and path.is_file()
            and report.rcept_no == expected['receipt']
            and report.raw_sha256 == expected['raw_sha256']
            and hashlib.sha256(path.read_bytes()).hexdigest() == expected['raw_sha256'])


class Command(BaseCommand):
    help = '팀 재현용 선별 보고서 수집 계획. --collect는 원문·해시 대조 및 파싱만 수행(승인·AI 없음).'

    def add_arguments(self, parser):
        parser.add_argument('--sources', default=str(
            settings.BASE_DIR.parent / 'docs/data/team_review_sources_2026_12_17.json'))
        parser.add_argument('--collect', action='store_true')

    def handle(self, *args, **options):
        try:
            plan = read_source_plan(options['sources'])
        except (OSError, KeyError, ValueError, TypeError):
            raise CommandError('SAMPLE_INVALID_SOURCE_PLAN') from None
        if not options['collect']:
            self.stdout.write(json.dumps(dict(reports=len(plan['reports']),
                as_of=plan['as_of'], ai_calls=0, saved=False)))
            return
        rows = []
        for expected in plan['reports']:
            try:
                report = BusinessReport.objects.filter(
                    company__corp_code=expected['corp_code'],
                    fiscal_year=expected['year'], report_type='A001', is_current=True,
                ).first()
                cached = report is not None and intact_source(report, expected)
                if not cached:
                    call_command('collect_dart_report',
                        corp_code=expected['corp_code'], year=expected['year'],
                        end=plan['as_of'], stdout=self.stderr)
                    report = BusinessReport.objects.get(
                        company__corp_code=expected['corp_code'],
                        fiscal_year=expected['year'], report_type='A001', is_current=True,
                    )
                    if not intact_source(report, expected):
                        raise DartError('SAMPLE_SOURCE_VERSION_OR_HASH_DIFFERS')
                blocks, created = parse_report(report.rcept_no)
            except (DartError, OSError) as error:
                code = str(error) if isinstance(error, DartError) else 'SAMPLE_RAW_UNREADABLE'
                raise CommandError(code) from None
            rows.append(dict(receipt=report.rcept_no, cached_source=cached,
                             created_blocks=created, blocks=len(blocks)))
            self.stdout.write(json.dumps(rows[-1]))
        self.stdout.write(json.dumps(dict(reports=len(rows),
            cached_sources=sum(r['cached_source'] for r in rows), ai_calls=0, approved=0)))
