"""Import searchable OpenDART companies without changing collected profiles."""

from datetime import datetime
import io
import json
import os
from pathlib import Path
import re
import zipfile

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from lxml import etree

from companies.models import Company
from industry_radar.services import DartClient, DartError, validate_archive


def catalog_rows(content):
    validate_archive(content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        xml = archive.read('CORPCODE.xml')
    check = xml.replace(b'\x00', b'').upper()
    if b'<!DOCTYPE' in check or b'<!ENTITY' in check:
        raise DartError('DART_UNSAFE_COMPANY_XML')
    root = etree.fromstring(xml, etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False,
    ))
    rows = {}
    for entry in root.findall('list'):
        code = entry.findtext('corp_code', '').strip()
        name = entry.findtext('corp_name', '').strip()
        stock = entry.findtext('stock_code', '').strip()
        modified = entry.findtext('modify_date', '').strip()
        if (not re.fullmatch(r'[0-9]{8}', code) or not 1 <= len(name) <= 200
                or (stock and not re.fullmatch(r'[0-9A-Z]{6}', stock)) or code in rows):
            raise DartError('DART_INVALID_COMPANY_CATALOG')
        rows[code] = Company(
            corp_code=code, name=name, stock_code=stock,
            dart_modified_on=datetime.strptime(modified, '%Y%m%d').date() if modified else None,
        )
    if not rows:
        raise DartError('DART_EMPTY_COMPANY_CATALOG')
    return rows


class Command(BaseCommand):
    help = 'OpenDART 기업 고유번호 원장을 검색용으로 저장합니다.'

    def add_arguments(self, parser):
        source = parser.add_mutually_exclusive_group(required=True)
        source.add_argument('--archive', type=Path)
        source.add_argument('--download', action='store_true')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            if options['download']:
                key = os.getenv('DART_API_KEY', '').strip()
                if not key or key == 'change-me':
                    raise CommandError('DART_KEY_NOT_CONFIGURED')
                content = DartClient(key).get('corpCode.xml', {}, binary=True)
            else:
                content = options['archive'].read_bytes()
            rows = catalog_rows(content)
        except DartError as error:
            raise CommandError(str(error)) from None
        except (OSError, KeyError, ValueError, etree.XMLSyntaxError):
            raise CommandError('DART_INVALID_COMPANY_CATALOG') from None

        before = Company.objects.count()
        if options['apply']:
            with transaction.atomic():
                Company.objects.bulk_create(rows.values(), batch_size=1000, ignore_conflicts=True)
        self.stdout.write(json.dumps({
            'catalog_companies': len(rows), 'catalog_listed': sum(bool(c.stock_code) for c in rows.values()),
            'companies_before': before, 'companies_after': Company.objects.count(),
            'saved': options['apply'],
        }))
