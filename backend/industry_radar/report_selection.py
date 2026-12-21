"""Public report versions at a cutoff, including withdrawal semantics."""

import hashlib

from django.db.models import BooleanField, Case, Exists, OuterRef, Q, Value, When

from .models import BusinessReport
from .parsing import PARSER_VERSION


def selected_report_ids(as_of):
    reports = BusinessReport.objects.filter(filed_at__date__lte=as_of)
    later = reports.filter(
        company_id=OuterRef('company_id'), fiscal_year=OuterRef('fiscal_year'),
        report_type=OuterRef('report_type'),
    ).filter(
        Q(filed_at__gt=OuterRef('filed_at'))
        | Q(filed_at=OuterRef('filed_at'), rcept_no__gt=OuterRef('rcept_no'))
        | Q(filed_at=OuterRef('filed_at'), rcept_no=OuterRef('rcept_no'), pk__gt=OuterRef('pk')),
    )
    return reports.annotate(_selected=Case(
        When(is_withdrawn=True, then=Value(False)), default=~Exists(later),
        output_field=BooleanField(),
    )).filter(_selected=True).values('pk')


def business_overview(report, paragraphs):
    if report.is_withdrawn:
        return None
    version = report.active_parser_version or PARSER_VERSION
    for block in paragraphs:
        if block.parser_version != version or len(block.text) < 60:
            continue
        if not any('사업의 개요' in title for title in block.section_path):
            continue
        if hashlib.sha256(block.text.encode('utf-8')).hexdigest() != block.text_sha256:
            continue
        text = block.text[:2000]
        return {
            'text': text, 'source_block_id': block.pk, 'section_path': block.section_path,
            'fiscal_year': report.fiscal_year, 'rcept_no': report.rcept_no,
            'source_url': report.source_url, 'char_start': 0, 'char_end': len(text),
            'truncated': len(text) < len(block.text),
        }
    return None
