"""Public company reads. No external collection or AI calls on this path."""

import re
import unicodedata

from django.db.models import Case, Count, Exists, OuterRef, Prefetch, Q, Value, When

from industry_radar.models import BusinessReport, CompanySnapshot
from .models import Company
from .industries import DIVISIONS, UNKNOWN, industry_group

INITIALS = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'


def rank_company_search(companies, query, *, suggestions=False):
    query = unicodedata.normalize('NFC', query)
    # Normalize keyboard compatibility jamo and isolated modern leading jamo.
    initials = {
        chr(0x1100 + index): initial for index, initial in enumerate(INITIALS)
    }
    query = ''.join(initials.get(char, char) for char in query)
    compact = ''.join(query.split())
    has_initials = any(char in INITIALS for char in compact)
    if has_initials:
        pattern = []
        for char in compact:
            if char in INITIALS:
                start = 0xAC00 + INITIALS.index(char) * 588
                pattern.append(f'[{char}{chr(start)}-{chr(start + 587)}]')
            else:
                pattern.append(re.escape(char))
        initial_pattern = r'\s*'.join(pattern)
        matches = [
            Q(name__iregex=f'^{initial_pattern}'),
            Q(name__iregex=initial_pattern),
        ]
    else:
        matches = [
            Q(name__iexact=query) | Q(stock_code__iexact=query) | Q(corp_code=query),
            Q(name__istartswith=query) | Q(stock_code__istartswith=query),
            Q(name__icontains=query) | Q(stock_code__icontains=query),
        ]
        if suggestions and len(compact) >= 2 and compact.isalnum():
            # Allow skipped characters when stronger matches do not fill the list.
            pattern = '.{0,3}'.join(re.escape(char) for char in compact)
            matches.append(Q(name__iregex=pattern))

    matching = Q()
    for match in matches:
        matching |= match
    reports = BusinessReport.objects.filter(
        company_id=OuterRef('pk'), is_current=True, is_withdrawn=False,
    )
    return companies.filter(matching).annotate(
        match_order=Case(*(When(match, then=Value(rank)) for rank, match in enumerate(matches))),
        has_current_report=Exists(reports),
        listed=Case(When(stock_code='', then=Value(False)), default=Value(True)),
    ).order_by('match_order', '-has_current_report', '-listed', 'stock_code', 'name', 'corp_code')


def annotated_reports():
    snapshots = CompanySnapshot.objects.filter(report_id=OuterRef('pk'))
    return BusinessReport.objects.annotate(
        public_ready=Exists(snapshots.filter(is_active=True, review_status='approved')),
        awaiting_review=Exists(snapshots.filter(
            review_status__in=['pending', 'review_required', 'machine_valid'],
        )),
    )


def company_queryset():
    reports = annotated_reports().filter(is_current=True, is_withdrawn=False)
    return Company.objects.annotate(
        has_current_report=Exists(reports.filter(company_id=OuterRef('pk'))),
        listed=Case(When(stock_code='', then=Value(False)), default=Value(True)),
    ).prefetch_related(Prefetch(
        'businessreport_set', queryset=reports, to_attr='public_reports',
    )).order_by('-has_current_report', '-listed', 'stock_code', 'name', 'corp_code')


def discovery_filters():
    """Aggregate stored codes only; public browsing never collects metadata."""
    rows = company_queryset().order_by().values('industry_code').annotate(
        company_count=Count('pk'),
        report_company_count=Count('pk', filter=Q(has_current_report=True)),
    )
    groups = {}
    total = with_reports = 0
    for row in rows:
        group = industry_group(row['industry_code'])
        item = groups.setdefault(group, {
            'value': group, 'label': DIVISIONS.get(group, '분류 미확인'),
            'count': 0, 'report_count': 0,
        })
        item['count'] += row['company_count']
        item['report_count'] += row['report_company_count']
        total += row['company_count']
        with_reports += row['report_company_count']
    return {
        'industry_groups': sorted(groups.values(), key=lambda item: (
            item['value'] == UNKNOWN, -item['report_count'], item['value'],
        )),
        'summary': {'total_companies': total, 'report_companies': with_reports},
    }


def analysis_status(reports):
    if any(report.public_ready for report in reports):
        return 'ready'
    if any(report.awaiting_review for report in reports):
        return 'review_required'
    return 'data_pending' if reports else 'no_reports'
