"""Versioned source blocks with explicit recovery provenance."""

import hashlib
import io
import re
import zipfile

from django.conf import settings
from django.db import transaction
from lxml import etree

from .models import BusinessReport, SourceBlock
from .services import DartError, validate_archive


PARSER_VERSION = 'business-xml-v3'
LEGACY_PARSER_VERSION = 'business-xml-v3-cp949-v1'


def tag(element):
    return etree.QName(element).localname.upper() if isinstance(element.tag, str) else ''


def text_of(element):
    return re.sub(r'\s+', ' ', ' '.join(element.itertext())).strip()


def parse_xml(content):
    check = content.replace(b'\x00', b'').upper()
    if b'<!DOCTYPE' in check or b'<!ENTITY' in check:
        raise DartError('PARSER_DTD_OR_ENTITY_REJECTED')
    options = dict(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    try:
        tree = etree.fromstring(content, etree.XMLParser(**options))
        return tree, {'mode': 'strict', 'errors': [], 'bare_ampersands_escaped': 0,
                      'literal_angle_strings_escaped': 0}
    except etree.XMLSyntaxError:
        pass
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise DartError('PARSER_UNSUPPORTED_ENCODING') from None
    # DART can contain literal strings such as <신 설> within paragraphs.
    # Preserve them as text; every repaired document stays quarantined.
    known_tags = set('''DOCUMENT DOCUMENT-NAME FORMULA-VERSION COMPANY-NAME
        SUMMARY BODY COVER COVER-TITLE CORRECTION SECTION-1 SECTION-2 SECTION-3
        SECTION-4 TITLE SUBTITLE P SPAN A TABLE TABLE-GROUP COLGROUP COL THEAD
        TBODY TFOOT TR TH TD TE TU LIBRARY EXTRACTION PGBRK IMAGE IMG
        IMG-CAPTION BR'''.split())
    angle_repairs = 0

    def escape_literal(match):
        nonlocal angle_repairs
        candidate = match.group(0)
        if candidate.startswith('<?xml'):
            return candidate
        name = re.match(r'</?([A-Za-z0-9_-]+)(?:\s|/?>)', candidate)
        if name and name.group(1) in known_tags:
            return candidate
        angle_repairs += 1
        return candidate.replace('<', '&lt;').replace('>', '&gt;')

    text = re.sub(r'<[^<>]*>', escape_literal, text)
    pattern = r'&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)'
    count = len(re.findall(pattern, text))
    normalized = re.sub(pattern, '&amp;', text).encode('utf-8')
    parser = etree.XMLParser(recover=True, **options)
    tree = etree.fromstring(normalized, parser)
    if tree is None:
        raise DartError('PARSER_EMPTY_DOCUMENT')
    # Error messages can include document content: store positions/types only.
    errors = [
        {'line': error.line, 'column': error.column, 'type': error.type_name}
        for error in parser.error_log
    ]
    return tree, {'mode': 'recovered', 'errors': errors, 'bare_ampersands_escaped': count,
                  'literal_angle_strings_escaped': angle_repairs}


def legacy_xml_bytes(content):
    """Strict, reversible decoding for verified mislabeled Korean filings."""
    try:
        text = content.decode('utf-8-sig')
        encoding = 'utf-8-sig'
    except UnicodeDecodeError:
        try:
            text = content.decode('cp949')
            if text.encode('cp949') != content:
                raise ValueError
        except (UnicodeError, ValueError):
            raise DartError('PARSER_UNSUPPORTED_ENCODING') from None
        encoding = 'cp949'
    normalized = re.sub(r'(<\?xml\b[^?]*\bencoding\s*=\s*[\"\x27])[^\"\x27]+',
                        r'\g<1>utf-8', text, count=1)
    return normalized.encode('utf-8'), encoding, text


def extract_blocks(content, *, legacy_encoding=False):
    validate_archive(content)
    documents = []
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for member in archive.infolist():
            if member.is_dir() or not member.filename.lower().endswith('.xml'):
                continue
            original = archive.read(member)
            if legacy_encoding:
                xml, encoding, original_text = legacy_xml_bytes(original)
            else:
                xml, encoding, original_text = original, 'utf-8-sig', None
            tree, diagnostics = parse_xml(xml)
            if legacy_encoding:
                diagnostics = {**diagnostics, 'source_encoding': encoding,
                               'encoding_method': 'strict_decode_roundtrip_no_replacement'}
            annual = any(
                tag(element) == 'DOCUMENT-NAME' and text_of(element) == '사업보고서'
                for element in tree.iter()
            )
            if annual:
                documents.append((member.filename, tree, diagnostics, original, original_text))
    if len(documents) != 1:
        raise DartError('PARSER_ANNUAL_DOCUMENT_NOT_UNIQUE')
    member, tree, diagnostics, original, original_text = documents[0]
    if original_text is None:
        original_text = original.decode('utf-8-sig')
    lines = original_text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    blocks = []
    chapter, section = '', ''
    in_business = False
    for element in tree.iter():
        name = tag(element)
        if name in {'TITLE', 'SUBTITLE'}:
            title = text_of(element)
            if re.match(r'^[IVX]+\.', title):
                chapter = title
                in_business = bool(re.match(r'^II\.\s*사업의\s*내용', title))
            section = title
        if not in_business or name not in {'P', 'TABLE'}:
            continue
        if any(tag(parent) in {'P', 'TABLE'} for parent in element.iterancestors()):
            continue
        text = text_of(element)
        if not text:
            continue
        table = None
        if name == 'TABLE':
            table = {'rows': [
                [
                    {'text': text_of(cell), 'rowspan': cell.get('ROWSPAN', '1'),
                     'colspan': cell.get('COLSPAN', '1')}
                    for cell in row if tag(cell) in {'TD', 'TH', 'TE', 'TU'}
                ]
                for row in element.iter() if tag(row) == 'TR'
            ]}
        isolated = False
        isolated_ampersands = 0
        # A recovered document can still contain intact individual paragraphs.
        # Require the original fragment and nearest heading to parse strictly,
        # and exactly match extracted text/section. Tables remain quarantined.
        if diagnostics['mode'] != 'strict' and name == 'P' and element.sourceline:
            start = offsets[element.sourceline - 1]
            fragment = re.match(r'\s*(<P(?:\s[^>]*)?>.*?</P>)', original_text[start:], re.S)
            headings = list(re.finditer(r'<(?:TITLE|SUBTITLE)\b[^>]*>.*?</(?:TITLE|SUBTITLE)>', original_text[:start], re.S))
            if fragment and headings:
                try:
                    # Escape only literal bare ampersands (e.g. E&M). Do not
                    # recover structure or repair unknown tags in this fragment.
                    pattern = r'&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)'
                    isolated_ampersands = len(re.findall(pattern, fragment[1]))
                    paragraph_xml = re.sub(pattern, '&amp;', fragment[1])
                    paragraph = etree.fromstring(paragraph_xml.encode('utf-8'), etree.XMLParser(
                        resolve_entities=False, no_network=True, load_dtd=False,
                    ))
                    heading = etree.fromstring(headings[-1][0].encode('utf-8'), etree.XMLParser(
                        resolve_entities=False, no_network=True, load_dtd=False,
                    ))
                    isolated = text_of(paragraph) == text and text_of(heading) == section
                except etree.XMLSyntaxError:
                    pass
        blocks.append({
            'block_key': f'b{len(blocks):06d}', 'order': len(blocks),
            'kind': 'table' if table is not None else 'paragraph',
            'section_path': list(dict.fromkeys(value for value in (chapter, section) if value)),
            'text': text, 'text_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
            'table_data': table,
            'review_state': 'ready' if diagnostics['mode'] == 'strict' or isolated else 'quarantined',
            'source_locator': {
                'member': member, 'line': element.sourceline,
                'xpath': tree.getroottree().getpath(element),
                'parsing': diagnostics,
                'isolated_original_paragraph_verified': isolated,
                'isolated_original_ampersands_escaped': isolated_ampersands,
            },
        })
    if not blocks:
        raise DartError('PARSER_BUSINESS_SECTION_EMPTY')
    return blocks


def parse_report(receipt, *, legacy_encoding=False):
    parser_version = LEGACY_PARSER_VERSION if legacy_encoding else PARSER_VERSION
    report = BusinessReport.objects.get(rcept_no=receipt)
    root = (settings.BASE_DIR.parent / 'data' / 'raw').resolve()
    path = (root / report.raw_path).resolve()
    if not path.is_relative_to(root):
        raise DartError('PARSER_UNSAFE_RAW_PATH')
    try:
        if path.stat().st_size > 80 * 1024 * 1024:
            raise DartError('PARSER_RAW_SIZE_LIMIT')
        content = path.read_bytes()
    except OSError:
        raise DartError('PARSER_RAW_UNREADABLE') from None
    if hashlib.sha256(content).hexdigest() != report.raw_sha256:
        raise DartError('PARSER_RAW_HASH_MISMATCH')
    blocks = extract_blocks(content, legacy_encoding=legacy_encoding)
    with transaction.atomic():
        report = BusinessReport.objects.select_for_update().get(pk=report.pk)
        existing = list(SourceBlock.objects.filter(
            report=report, parser_version=parser_version,
        ).order_by('order').values(*blocks[0].keys()))
        if existing:
            if existing != blocks:
                raise DartError('PARSER_VERSION_CONTENT_CHANGED')
            return blocks, False
        SourceBlock.objects.bulk_create([
            SourceBlock(report=report, parser_version=parser_version, **block)
            for block in blocks
        ])
    # Activation is a separate review step; never approve recovered XML here.
    return blocks, True
