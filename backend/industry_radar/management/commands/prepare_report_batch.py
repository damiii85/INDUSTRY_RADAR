"""Resolve stock-code targets against a public DART company-code archive."""

from collections import defaultdict
import csv
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import zipfile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from lxml import etree

from industry_radar.services import DartClient, DartError, validate_archive
from .collect_report_batch import read_targets, write_json


def resolve_targets(target_path, archive_bytes, as_of):
    datetime.strptime(as_of, '%Y%m%d')
    if not re.fullmatch(r'\d{8}', as_of):
        raise ValueError('invalid date')
    validate_archive(archive_bytes)
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        xml = archive.read('CORPCODE.xml')
    check = xml.replace(b'\x00', b'').upper()
    if b'<!DOCTYPE' in check or b'<!ENTITY' in check:
        raise DartError('BATCH_UNSAFE_COMPANY_XML')
    root = etree.fromstring(xml, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    listed = defaultdict(list)
    for row in root.findall('list'):
        stock = row.findtext('stock_code', '').strip()
        if stock:
            listed[stock].append(row)
    companies = []
    with Path(target_path).open(encoding='utf-8', newline='') as source:
        for target in csv.DictReader(source):
            stock = target['stock_code']
            if len(listed[stock]) != 1:
                raise DartError('BATCH_STOCK_CODE_NOT_UNIQUE')
            row = listed[stock][0]
            companies.append(dict(corp_code=row.findtext('corp_code'), name=row.findtext('corp_name'),
                                  stock_code=stock, sampling_category=target['sampling_category']))
    return dict(years=[2021, 2022, 2023, 2024, 2025], as_of=as_of, companies=companies,
                corp_code_cache_sha256=hashlib.sha256(archive_bytes).hexdigest())


class Command(BaseCommand):
    help = '종목코드 CSV를 DART 기업코드에 대조해 수집 manifest 생성. --download만 원장 API 1회 호출.'

    def add_arguments(self, parser):
        parser.add_argument('--targets', default=str(settings.BASE_DIR.parent/'docs/data/collection_targets_120.csv'))
        source = parser.add_mutually_exclusive_group(required=True)
        source.add_argument('--corp-codes', help='기존 corpCode.xml ZIP 경로')
        source.add_argument('--download', action='store_true')
        parser.add_argument('--as-of', required=True, help='접수일 상한 YYYYMMDD')
        parser.add_argument('--output', required=True)

    def handle(self, *args, **options):
        try:
            if options['download']:
                key = os.getenv('DART_API_KEY', '').strip()
                if not key or key == 'change-me':
                    raise CommandError('DART_KEY_NOT_CONFIGURED')
                archive = DartClient(key).get('corpCode.xml', {}, binary=True)
            else:
                archive = Path(options['corp_codes']).read_bytes()
            plan = resolve_targets(options['targets'], archive, options['as_of'])
            output = Path(options['output'])
            if output.exists():
                if json.loads(output.read_text(encoding='utf-8')) != plan:
                    raise CommandError('BATCH_EXISTING_MANIFEST_DIFFERS')
            else:
                output.parent.mkdir(parents=True, exist_ok=True)
                # Validate before publishing a manifest; invalid targets leave no output.
                temporary = output.with_suffix('.validate.tmp')
                try:
                    write_json(temporary, plan)
                    read_targets(temporary)
                    temporary.replace(output)
                finally:
                    temporary.unlink(missing_ok=True)
            read_targets(output)
        except DartError as error:
            raise CommandError(str(error)) from None
        except (OSError, ValueError, KeyError, TypeError, etree.XMLSyntaxError):
            raise CommandError('BATCH_INVALID_TARGET_SOURCE') from None
        self.stdout.write(json.dumps(dict(companies=len(plan['companies']),
            reports=len(plan['companies'])*5, api_calls=int(options['download']), output=str(output))))
