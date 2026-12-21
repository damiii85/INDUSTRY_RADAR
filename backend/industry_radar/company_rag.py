"""Company-scoped retrieval over intact public paragraphs and financial facts.

Negative retrieval handles identify financial snapshots, never SourceBlock rows.
Public citations retain source_kind/source_id and the original DART receipt.
"""

import hashlib
import re

from .financials import financial_metrics, intact_financial_snapshot
from .models import BusinessReport, CompanyFinancialSnapshot, SourceBlock
from .parsing import PARSER_VERSION
from .report_selection import selected_report_ids


VERSION = 'company-disclosure-lexical-v1'
LABELS = {
    'revenue': ('매출액', None),
    'previous_revenue': ('전기 매출액', None),
    'revenue_growth_percent': ('매출 증가율', '%'),
    'cost_of_sales': ('매출원가', None),
    'cost_ratio_percent': ('원가율', '%'),
    'previous_cost_ratio_percent': ('전기 원가율', '%'),
    'cost_ratio_change_pp': ('원가율 변화', '%p'),
}


def reports_for(company_id, as_of):
    return BusinessReport.objects.filter(
        pk__in=selected_report_ids(as_of), company_id=company_id,
        report_type__in=['A001', 'AUDIT'],
    ).order_by('-fiscal_year', '-filed_at')


def passage(handle, text, report, section, *, block=None, offset=0, kind='paragraph'):
    proof = {
        'source_block_id': block.pk if block else None,
        'source_id': f'block:{block.pk}:{offset}' if block else f'financial:{-handle}',
        'source_kind': kind, 'rcept_no': report.rcept_no,
        'fiscal_year': report.fiscal_year, 'section_path': section,
        'source_url': report.source_url,
        'excerpt': {'leading_omitted': offset > 0,
                    'trailing_omitted': bool(block and offset + len(text) < len(block.text))},
    }
    return {'source_block_id': handle, 'text': text, 'offset': offset, 'proof': proof}


def retrieve_company(params):
    reports = list(reports_for(params['company_id'], params['as_of']).filter(
        fiscal_year__in=params['years']))
    by_id = {report.pk: report for report in reports}
    query = params['question']
    if re.match(r'^(그럼|그러면|그|이 내용|이것|해당|언제|왜)', query):
        query = ' '.join([*params.get('previous_questions', []), query])
    terms = set(re.findall(r'[가-힣a-zA-Z0-9]{2,}', query.casefold()))
    terms -= {'무엇인가요', '알려주세요', '있나요', '어떤', '회사', '기업', '자료', '내용'}
    grams = {term[i:i + 2] for term in terms for i in range(len(term) - 1)}
    candidates = []
    for block in SourceBlock.objects.filter(
        report_id__in=by_id, review_state='ready', kind='paragraph',
    ).order_by('report_id', 'order', 'pk').iterator():
        report = by_id[block.report_id]
        if (block.parser_version != (report.active_parser_version or PARSER_VERSION)
                or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256):
            continue
        for offset in range(0, len(block.text), 900):
            text = block.text[offset:offset + 1200]
            if text.strip():
                candidates.append(passage(block.pk, text, report, block.section_path,
                                          block=block, offset=offset))
    for snapshot in CompanyFinancialSnapshot.objects.filter(report_id__in=by_id).select_related('report'):
        if not intact_financial_snapshot(snapshot):
            continue
        metrics = financial_metrics(snapshot, params['as_of'])
        scope = '연결' if snapshot.scope == 'CFS' else '별도'
        basis = '감사보고서 회계기준' if metrics['accounting_basis'] == 'audit_local_gaap' else 'DART 재무제표'
        lines = [f'{snapshot.report.fiscal_year}년 {scope} 기준 ({basis}, 통화 {snapshot.currency}).']
        for key, (label, unit) in LABELS.items():
            if metrics.get(key) is not None:
                lines.append(f'{label}: {metrics[key]}{unit or snapshot.currency}.')
        lines.append('증가율과 원가율은 수집된 재무 수치로 계산한 값이며 제품별 원가를 뜻하지 않습니다.')
        if metrics['comparison_status'] != 'comparable':
            lines.append('전기 비교 기간을 검증하지 못하여 증가율은 제공하지 않습니다.')
        candidates.append(passage(-snapshot.pk, '\n'.join(lines), snapshot.report,
                                  ['재무제표', scope, '검증된 수치 및 계산 지표'], kind='financial'))
    ranked = []
    for item in candidates:
        lowered = item['text'].casefold()
        score = 3 * sum(term in lowered for term in terms) + sum(gram in lowered for gram in grams)
        if score:
            item['score'] = score
            ranked.append(item)
    ranked.sort(key=lambda item: (-item['score'], -item['proof']['fiscal_year'],
                                  item['source_block_id'], item['offset']))
    # A long paragraph must not occupy the entire context with overlapping windows.
    selected, used = [], set()
    for item in ranked:
        handle = item['source_block_id']
        if handle not in used:
            selected.append(item)
            used.add(handle)
        if len(selected) == 5:
            break
    return selected
