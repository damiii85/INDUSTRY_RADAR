"""Extract current-year audited R&D expense from an intact stored statement.

No network requests, XML recovery, inferred totals or existing data replacement.
"""
import hashlib
import io
import re
from zipfile import ZipFile

from django.conf import settings
from django.db import transaction

from .financials import amount
from .models import SourceBlock
from .operating_facts import prepare_facts, save_facts
from .parsing import legacy_xml_bytes, parse_xml, tag, text_of
from .services import DartError, validate_archive


def audit_research_source(report):
    if report.report_type != 'AUDIT' or not report.is_current or report.is_withdrawn:
        raise DartError('AUDIT_RD_UNSUPPORTED_REPORT')
    root = (settings.BASE_DIR.parent / 'data/raw').resolve()
    path = (root / report.raw_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise DartError('OPERATING_ARCHIVE_MISSING')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != report.raw_sha256:
        raise DartError('OPERATING_ARCHIVE_MISMATCH')
    validate_archive(raw)
    with ZipFile(io.BytesIO(raw)) as archive:
        members = [name for name in archive.namelist() if name.lower().endswith('.xml')]
        if len(members) != 1:
            raise DartError('AUDIT_DOCUMENT_AMBIGUOUS')
        content, _, _ = legacy_xml_bytes(archive.read(members[0]))
    tree, diagnostics = parse_xml(content)
    if diagnostics['mode'] != 'strict':
        raise DartError('AUDIT_REQUIRES_STRICT_XML')
    found = []
    for table in tree.iter('TABLE'):
        rows = [row for row in table.iter() if tag(row) == 'TR']
        account_codes = {cell.get('ACODE') for row in rows for cell in row}
        if not {'12100000010000', '12200000010000'} <= account_codes:
            continue
        unit_element = table.getprevious()
        context = text_of(unit_element) if unit_element is not None else ''
        periods = re.findall(
            r'(\d{4})년\s*0?1월\s*0?1일부터\s*\1년\s*12월\s*31일까지', context,
        )
        if (periods != [str(report.fiscal_year), str(report.fiscal_year - 1)]
                or not re.search(r'단위\s*:\s*원\s*\)', context)
                or report.company.name.replace(' ', '') not in context.replace(' ', '')
                or str(report.period_end) != f'{report.fiscal_year}-12-31'):
            raise DartError('AUDIT_PERIOD_OR_UNIT_UNVERIFIED')
        headings = text_of(rows[0]) if rows else ''
        if not re.search(r'당.*전', headings):
            raise DartError('AUDIT_RD_COLUMN_UNVERIFIED')
        for row_index, row in enumerate(rows):
            cells = [cell for cell in row if tag(cell) in {'TD', 'TH', 'TE', 'TU'}]
            if not cells or text_of(cells[0]) != '경상연구개발비':
                continue
            values = [(index, text_of(cell)) for index, cell in enumerate(cells[1:], 1)
                      if text_of(cell)]
            if len(values) != 2:
                raise DartError('AUDIT_AMBIGUOUS_ACCOUNT')
            current, previous = (amount(value) for _, value in values)
            if current is None or previous is None:
                raise DartError('AUDIT_RD_AMOUNT_UNVERIFIED')
            found.append((unit_element, table, row_index, values[0][0], values[0][1]))
    if len(found) != 1:
        raise DartError('AUDIT_RD_STATEMENT_AMBIGUOUS')
    unit_element, table, row_index, column_index, value = found[0]
    blocks = []
    unit_kind = 'table' if tag(unit_element) == 'TABLE' else 'paragraph'
    for key, order, kind, element in (
        ('b900000', 900000, unit_kind, unit_element),
        ('b900001', 900001, 'table', table),
    ):
        text = text_of(element)
        rows = {'rows': [[{'text': text_of(cell)} for cell in row
                          if tag(cell) in {'TD', 'TH', 'TE', 'TU'}]
                         for row in element.iter() if tag(row) == 'TR']} if kind == 'table' else None
        blocks.append({'block_key': key, 'order': order, 'kind': kind, 'text': text,
                       'section_path': ['감사보고서', '손익계산서'],
                       'text_sha256': hashlib.sha256(text.encode()).hexdigest(),
                       'table_data': rows, 'review_state': 'ready',
                       'source_locator': {'member': members[0], 'line': element.sourceline,
                                          'xpath': element.getroottree().getpath(element)}})
    manifest = {'receipt': report.rcept_no, 'fiscal_year': report.fiscal_year, 'facts': [{
        'block_key': 'b900001', 'unit_block_key': 'b900000',
        'metric_key': 'research-recurring-expense', 'label': '경상연구개발비',
        'value': value, 'unit': '원', 'scope': '별도 · 감사보고서 손익계산서 경상 비용',
        'row': row_index, 'column': column_index,
    }]}
    return blocks, manifest


@transaction.atomic
def save_audit_research(report, blocks, manifest):
    for values in blocks:
        values = dict(values)
        key = values.pop('block_key')
        block, _ = SourceBlock.objects.get_or_create(
            report=report, parser_version=report.active_parser_version,
            block_key=key, defaults=values,
        )
        if any(getattr(block, field) != value for field, value in values.items()):
            raise DartError('AUDIT_RD_SOURCE_CHANGED')
    return save_facts(prepare_facts(manifest))
