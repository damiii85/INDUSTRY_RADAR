"""Company-scoped retrieval over intact public paragraphs and financial facts.

Negative even/odd handles identify financial/operating facts, never SourceBlock rows.
Public citations retain source_kind/source_id and the original DART receipt.
"""

import hashlib
import re

from .financials import financial_metrics, intact_financial_snapshot
from .models import BusinessReport, CompanyFinancialSnapshot, SourceBlock
from .parsing import PARSER_VERSION
from .operating_facts import report_operations
from .report_selection import selected_report_ids


VERSION = 'company-disclosure-lexical-v3-operating'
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
    ).select_related('company').order_by('-fiscal_year', '-filed_at')


def passage(handle, text, report, section, *, block=None, offset=0, kind='paragraph', source_id=None):
    proof = {
        'source_block_id': block.pk if block else None,
        'source_id': source_id or (f'block:{block.pk}:{offset}' if block else f'financial:{-handle}'),
        'source_kind': kind, 'rcept_no': report.rcept_no,
        'company_id': report.company_id,
        'company_name': report.company.name,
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
    financial_question = bool(re.search(r'매출|원가|실적|증가율|성장률', query))
    research_question = bool(re.search(r'연구|개발비|R&D', query, re.IGNORECASE))
    production_question = bool(re.search(r'양산|생산.*시작|공급.*시작', query))
    if re.match(r'^(그럼|그러면|그|이 내용|이것|해당|언제|왜)', query) or (
        production_question and len(query) < 40
    ):
        query = ' '.join([*params.get('previous_questions', []), query])
    # Expand retrieval vocabulary only. These words are never answer evidence.
    if financial_question:
        query += ' 매출액 전기 매출 증가율 원가율'
    if production_question:
        query += ' 양산 생산 개시 공급 시작'
    if research_question:
        query += ' 연구개발 연구개발비 연구개발비용 경상연구개발비'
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
    for snapshot in CompanyFinancialSnapshot.objects.filter(report_id__in=by_id).select_related('report__company'):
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
        candidates.append(passage(-2 * snapshot.pk, '\n'.join(lines), snapshot.report,
                                  ['재무제표', scope, '검증된 수치 및 계산 지표'], kind='financial',
                                  source_id=f'financial:{snapshot.pk}'))
    for report in reports:
        for fact in report_operations(report):
            basis = '감사보고서 회계기준' if report.report_type == 'AUDIT' else '사업보고서'
            lines = [f'{report.company.name}, {report.fiscal_year}년 ({basis}).',
                     f"{fact['label']}: {fact['value']} {fact['unit']}.",
                     f"공시 범위: {fact['scope'] or '확인 불가'}.",
                     f"원문 표 행: {' | '.join(fact['source']['cells'])}."]
            if fact['source']['unit_note']:
                lines.append(f"원문 기간·단위: {fact['source']['unit_note']}.")
            item = passage(-2 * fact['key'] - 1, '\n'.join(lines), report,
                           fact['source']['section'], kind='operating',
                           source_id=f"operating:{fact['key']}")
            item['proof']['metric_label'] = fact['label']
            item['proof']['metric_scope'] = fact['scope']
            candidates.append(item)
    ranked = []
    for item in candidates:
        lowered = item['text'].casefold()
        score = 3 * sum(term in lowered for term in terms) + sum(gram in lowered for gram in grams)
        if score:
            item['score'] = score
            ranked.append(item)
    ranked.sort(key=lambda item: (
                                  -(research_question and item['proof']['source_kind'] == 'operating'
                                    and bool(re.search(r'연구개발|개발비', item['proof'].get('metric_label', '')))),
                                  -(financial_question and item['proof']['source_kind'] == 'financial'),
                                  -item['score'], -item['proof']['fiscal_year'],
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


def suggested_company_questions(params):
    """Offer only questions whose required evidence is present; no AI call."""
    questions = []
    business = '공시에서 설명하는 주요 사업은 무엇인가요?'
    passages = retrieve_company({**params, 'question': business})
    if any(item['proof']['source_kind'] == 'paragraph' and any(
        '사업의 개요' in section for section in item['proof']['section_path']
    ) for item in passages):
        questions.append(business)
    financials = retrieve_company({**params, 'question': '매출액 증가율'})
    financial_text = '\n'.join(item['text'] for item in financials
                               if item['proof']['source_kind'] == 'financial')
    if '매출액: ' in financial_text:
        questions.append('선택한 연도의 회사 전체 매출액은 얼마인가요?')
    if '매출 증가율: ' in financial_text:
        questions.append('검증된 전년 대비 매출 증가율은 얼마인가요?')
    research = retrieve_company({**params, 'question': '연구개발비 비용 합계'})
    if any(item['proof']['source_kind'] == 'operating'
           and re.search(r'(?:경상연구개발비|연구개발비용 합계):', item['text']) for item in research):
        questions.append('공시에서 확인되는 연구개발비와 산정 범위는 무엇인가요?')
    return questions


COMPARISON_VERSION = 'two-company-disclosure-lexical-v2-operating'


def retrieve_comparison(params):
    """Reserve five passages per company; never let one company crowd out the other."""
    passages = []
    for company_id, role in ((params['company_id'], 'company'), (params['peer_id'], 'peer')):
        for item in retrieve_company({**params, 'company_id': company_id}):
            item['proof']['company_role'] = role
            passages.append(item)
    return passages


def suggested_comparison_questions(params):
    left = set(suggested_company_questions(params))
    right = set(suggested_company_questions({**params, 'company_id': params['peer_id']}))
    questions = {
        '공시에서 설명하는 주요 사업은 무엇인가요?': '두 기업의 주요 사업을 공시 근거로 비교해 주세요.',
        '선택한 연도의 회사 전체 매출액은 얼마인가요?': '두 기업의 회사 전체 매출액과 회계 기준을 각각 알려주세요.',
        '검증된 전년 대비 매출 증가율은 얼마인가요?': '두 기업의 검증된 전년 대비 매출 증가율을 각각 비교해 주세요.',
        '공시에서 확인되는 연구개발비와 산정 범위는 무엇인가요?': '두 기업의 연구개발비와 공시 산정 범위를 각각 비교해 주세요.',
    }
    return [question for key, question in questions.items() if key in left & right]
