"""Serial, resumable annual-report collection without AI or approval."""

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from industry_radar.parsing import PARSER_VERSION, parse_report
from industry_radar.services import DartClient, DartError, collect_annual_report


def read_targets(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    years, companies, as_of = data['years'], data['companies'], data['as_of']
    if (not years or len(years) > 5 or len(set(years)) != len(years)
            or any(type(year) is not int or not 2021 <= year <= 2025 for year in years)
            or not companies or len(companies) > 120
            or not isinstance(as_of, str) or not re.fullmatch(r'\d{8}', as_of)):
        raise ValueError('invalid scope')
    datetime.strptime(as_of, '%Y%m%d')
    codes = set()
    for company in companies:
        code, stock = company['corp_code'], company['stock_code']
        if (not isinstance(code, str) or not re.fullmatch(r'\d{8}', code)
                or code in codes or not re.fullmatch(r'\d{6}', stock)):
            raise ValueError('invalid company')
        codes.add(code)
    return data


def write_json(path, data):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


class BatchClient(DartClient):
    """Cache listings/profile within this bounded run, never API keys."""

    def __init__(self, key, company, folder, as_of):
        super().__init__(key)
        self.company = company
        self.folder = folder
        self.as_of = as_of
        self.calls = 0

    def get(self, endpoint, params, binary=False):
        self.calls += 1
        value = super().get(endpoint, params, binary=binary)
        if endpoint == 'company.json':
            if value.get('stock_code') != self.company['stock_code']:
                raise DartError('DART_STOCK_CODE_MISMATCH')
        return value

    def profile(self):
        path = self.folder / f"{self.company['corp_code']}-profile.json"
        if not path.exists():
            write_json(path, self.get('company.json', {'corp_code': self.company['corp_code']}))
        return json.loads(path.read_text(encoding='utf-8'))

    def filings(self, corp_code, start, end):
        if corp_code != self.company['corp_code'] or end != self.as_of:
            raise DartError('DART_BATCH_SCOPE_MISMATCH')
        path = self.folder / f'{corp_code}-filings.json'
        if not path.exists():
            write_json(path, super().filings(corp_code, '20210101', end))
        return json.loads(path.read_text(encoding='utf-8'))


class CachedProfileClient:
    def __init__(self, client):
        self.client = client

    def get(self, endpoint, params, binary=False):
        if endpoint == 'company.json':
            return self.client.profile()
        return self.client.get(endpoint, params, binary=binary)

    def filings(self, *args):
        return self.client.filings(*args)


class Command(BaseCommand):
    help = '최대 120개사·5개년 수집 계획. --apply로 직렬 수집·파싱. AI 호출·공개 승인 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--limit', type=int, default=600)

    def handle(self, *args, **options):
        try:
            plan = read_targets(options['manifest'])
        except (OSError, ValueError, KeyError, TypeError):
            raise CommandError('BATCH_INVALID_MANIFEST') from None
        if not 1 <= options['limit'] <= 600:
            raise CommandError('BATCH_INVALID_LIMIT')
        if not options['apply']:
            self.stdout.write(json.dumps(dict(companies=len(plan['companies']),
                planned_reports=len(plan['companies'])*len(plan['years']),
                as_of=plan['as_of'], ai_calls=0, saved=False)))
            return
        key = os.getenv('DART_API_KEY', '').strip()
        if not key or key == 'change-me':
            raise CommandError('DART_KEY_NOT_CONFIGURED')
        signature = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
        folder = settings.BASE_DIR.parent/'data/processed/report-batches'/signature
        folder.mkdir(parents=True, exist_ok=True)
        lock = folder/'running.lock'
        try:
            descriptor = lock.open('x')
        except FileExistsError:
            raise CommandError('BATCH_ALREADY_RUNNING: inspect running.lock before resuming') from None
        try:
            descriptor.write(str(os.getpid()))
            descriptor.close()
            self.run_batch(plan, folder, key, options['limit'])
        finally:
            lock.unlink(missing_ok=True)

    def run_batch(self, plan, folder, key, limit):
        path = folder/'progress.json'
        progress = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        processed = 0
        for company in plan['companies']:
            client = BatchClient(key, company, folder, plan['as_of'])
            adapter = CachedProfileClient(client)
            for year in plan['years']:
                row_key = f"{company['corp_code']}:{year}"
                if progress.get(row_key, {}).get('status') in ('parsed', 'missing', 'failed'):
                    continue
                if processed >= limit:
                    return
                started = time.monotonic()
                row = dict(company=company['name'], corp_code=company['corp_code'],
                           stock_code=company['stock_code'], year=year)
                stop = None
                try:
                    # Do not count multiple corrections as additional annual reports.
                    _, report, created = collect_annual_report(adapter, company['corp_code'],
                        year, f'{year}0101', plan['as_of'])
                    row.update(receipt=report.rcept_no, raw_sha256=report.raw_sha256,
                               source_url=report.source_url)
                    blocks, _ = parse_report(report.rcept_no)
                    row.update(status='parsed', receipt=report.rcept_no, created=created,
                        raw_sha256=report.raw_sha256, parser_version=PARSER_VERSION,
                        blocks=len(blocks), ready=sum(b['review_state']=='ready' for b in blocks),
                        ready_paragraphs=sum(b['review_state']=='ready' and b['kind']=='paragraph'
                                             for b in blocks),
                        source_url=report.source_url)
                except DartError as error:
                    code = str(error)
                    row.update(status='missing' if code in ('DART_ANNUAL_REPORT_NOT_FOUND', 'DART_013', 'DART_014')
                               else 'failed', error=code)
                    if (code not in ('DART_ANNUAL_REPORT_NOT_FOUND', 'DART_013', 'DART_014')
                            and not code.startswith('PARSER_')):
                        stop = code
                except Exception as error:
                    row.update(status='failed', error=type(error).__name__)
                    stop = 'BATCH_UNEXPECTED_FAILURE'
                row['elapsed_seconds'] = round(time.monotonic()-started, 2)
                row['api_calls_company_session'] = client.calls
                progress[row_key] = row
                write_json(path, progress)
                self.stdout.write(json.dumps(row, ensure_ascii=True))
                self.stdout.flush()
                processed += 1
                if stop:
                    raise CommandError(stop)
        values = list(progress.values())
        self.stdout.write(json.dumps(dict(manifest=str(path),
            parsed=sum(r['status']=='parsed' for r in values),
            missing=sum(r['status']=='missing' for r in values), ai_calls=0, approved=0)))
