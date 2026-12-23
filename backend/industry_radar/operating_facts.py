"""Publish individually checked cells without changing parser review status."""

import hashlib
import io
from pathlib import Path
import re
from zipfile import ZipFile

from django.conf import settings
from django.db import transaction
from lxml import etree
from rest_framework import serializers

from accounts.serializers import StrictSerializer
from .models import BusinessReport, ReportOperatingFact, SourceBlock
from .parsing import PARSER_VERSION, legacy_xml_bytes, tag, text_of
from .services import DartError, validate_archive


class OperatingCell(StrictSerializer):
    block_key = serializers.RegexField(r'\Ab[0-9]{6}\Z')
    unit_block_key = serializers.RegexField(r'\Ab[0-9]{6}\Z', required=False)
    metric_key = serializers.SlugField(max_length=80)
    label = serializers.CharField(max_length=100)
    value = serializers.CharField(max_length=200)
    unit = serializers.CharField(max_length=20, default='', allow_blank=True)
    scope = serializers.CharField(max_length=180, default='', allow_blank=True)
    row = serializers.IntegerField(min_value=0, max_value=500)
    column = serializers.IntegerField(min_value=0, max_value=100)


class OperatingReport(StrictSerializer):
    receipt = serializers.RegexField(r'\A[0-9]{14}\Z')
    fiscal_year = serializers.IntegerField(min_value=2015, max_value=9999)
    facts = OperatingCell(many=True, allow_empty=False, max_length=40)


def original_element(archive, block, element_type):
    locator = block.source_locator
    try:
        content = archive.read(locator['member'])
        _, _, original = legacy_xml_bytes(content)
        offset = locator['line'] - 1
    except (KeyError, UnicodeDecodeError, TypeError):
        raise DartError('OPERATING_SOURCE_LOCATOR') from None
    lines = original.splitlines(keepends=True)
    if not 0 <= offset < len(lines):
        raise DartError('OPERATING_SOURCE_LOCATOR')
    fragment = re.match(
        rf'\s*(<{element_type}(?:\s[^>]*)?>.*?</{element_type}>)',
        ''.join(lines[offset:]), re.DOTALL,
    )
    if not fragment:
        raise DartError('OPERATING_SOURCE_FRAGMENT')
    raw = fragment[1].encode()
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise DartError('OPERATING_UNSAFE_FRAGMENT')
    try:
        element = etree.fromstring(raw, etree.XMLParser(
            resolve_entities=False, no_network=True, load_dtd=False,
        ))
    except etree.XMLSyntaxError:
        raise DartError('OPERATING_INVALID_FRAGMENT') from None
    if (text_of(element) != block.text
            or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256):
        raise DartError('OPERATING_BLOCK_MISMATCH')
    return element


def prepare_facts(payload):
    serializer = OperatingReport(data=payload)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    report = BusinessReport.objects.filter(
        rcept_no=data['receipt'], fiscal_year=data['fiscal_year'], report_type__in=['A001', 'AUDIT'],
        is_current=True, is_withdrawn=False,
    ).first()
    if report is None:
        raise DartError('OPERATING_REPORT_NOT_FOUND')
    root = (settings.BASE_DIR.parent / 'data/raw').resolve()
    path = (root / report.raw_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise DartError('OPERATING_ARCHIVE_MISSING')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != report.raw_sha256:
        raise DartError('OPERATING_ARCHIVE_MISMATCH')
    validate_archive(raw)
    version = report.active_parser_version or PARSER_VERSION
    keys = {key for item in data['facts'] for key in (
        item['block_key'], item.get('unit_block_key'),
    ) if key}
    blocks = {block.block_key: block for block in SourceBlock.objects.filter(
        report=report, parser_version=version, block_key__in=keys,
    )}
    prepared = []
    parsed = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        for item in data['facts']:
            block = blocks.get(item['block_key'])
            audit_income = bool(report.report_type == 'AUDIT' and block
                                and block.section_path == ['감사보고서', '손익계산서'])
            if not block or block.kind != 'table' or (not any(
                '연구개발활동' in section or '원재료 및 생산설비' in section
                for section in block.section_path
            ) and not audit_income):
                raise DartError('OPERATING_TABLE_NOT_FOUND')
            if block.pk not in parsed:
                element = original_element(archive, block, 'TABLE')
                parsed[block.pk] = [cells for row in element.iter() if tag(row) == 'TR'
                                    and (cells := [text_of(cell) for cell in row
                                                   if tag(cell) in {'TD', 'TH', 'TE', 'TU'}])]
            try:
                cell = parsed[block.pk][item['row']][item['column']]
            except IndexError:
                raise DartError('OPERATING_CELL_NOT_FOUND') from None
            if cell != item['value']:
                raise DartError('OPERATING_CELL_MISMATCH')
            unit = item['unit']
            unit_block = blocks.get(item.get('unit_block_key'))
            if unit_block:
                if unit_block.section_path != block.section_path or unit_block.order != block.order - 1:
                    raise DartError('OPERATING_UNIT_CONTEXT')
                original_element(archive, unit_block, 'TABLE' if unit_block.kind == 'table' else 'P')
                if not unit or not re.search(rf'단위\s*:\s*{re.escape(unit)}(?:\s|[,)]|$)', unit_block.text):
                    raise DartError('OPERATING_UNIT_MISMATCH')
            elif unit and (unit != '%' or not cell.endswith('%')):
                raise DartError('OPERATING_UNIT_REQUIRED')
            prepared.append((block, item, unit_block))
    return prepared


@transaction.atomic
def save_facts(prepared):
    created_count = 0
    for block, item, unit_block in prepared:
        values = {'label': item['label'], 'reported_value': item['value'], 'unit': item['unit'],
                  'scope': item['scope'], 'row_index': item['row'], 'column_index': item['column'],
                  'unit_block_id': unit_block.pk if unit_block else None}
        fact, created = ReportOperatingFact.objects.get_or_create(
            block=block, metric_key=item['metric_key'], defaults=values,
        )
        if any(getattr(fact, key) != value for key, value in values.items()):
            raise DartError('OPERATING_FACT_CHANGED_REVIEW_REQUIRED')
        created_count += int(created)
    return created_count


def report_operations(report):
    facts = ReportOperatingFact.objects.filter(
        block__report=report, block__parser_version=report.active_parser_version or PARSER_VERSION,
    ).select_related('block', 'unit_block').order_by('pk')
    operations = []
    for fact in facts:
        if any(hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256
               for block in (fact.block, fact.unit_block) if block):
            continue
        rows = [row for row in (fact.block.table_data or {}).get('rows', []) if row]
        try:
            row = rows[fact.row_index]
            value = row[fact.column_index]['text']
        except (IndexError, KeyError, TypeError):
            continue
        if value != fact.reported_value:
            continue
        if fact.unit_block:
            if (fact.unit_block.section_path != fact.block.section_path
                    or fact.unit_block.order != fact.block.order - 1
                    or not fact.unit or not re.search(
                        rf'단위\s*:\s*{re.escape(fact.unit)}(?:\s|[,)]|$)', fact.unit_block.text,
                    )):
                continue
        elif fact.unit and (fact.unit != '%' or not value.endswith('%')):
            continue
        operations.append({
            'key': fact.pk, 'label': fact.label, 'value': value, 'unit': fact.unit,
            'scope': fact.scope,
            'source': {'rcept_no': report.rcept_no, 'url': report.source_url,
                       'section': fact.block.section_path, 'cells': [cell['text'] for cell in row],
                       'unit_note': fact.unit_block.text if fact.unit_block else None},
        })
    return operations
