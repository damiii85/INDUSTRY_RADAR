"""Reviewed revenue structure comparison. No LLM arithmetic or causal claims."""

from decimal import Decimal
import hashlib

from .models import SourceBlock


def valid_evidence(report_id, proofs):
    if not isinstance(proofs, list) or not proofs:
        return False
    for proof in proofs:
        if not isinstance(proof, dict) or type(proof.get('source_block_id')) is not int:
            return False
        quote = proof.get('quote')
        block = SourceBlock.objects.filter(pk=proof['source_block_id'], report_id=report_id,
                                           review_state='ready').first()
        if (not block or not isinstance(quote, str) or not quote.strip()
                or quote not in block.text
                or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256):
            return False
    return True


def valid_structure(structure):
    if (structure.period_start > structure.period_end or structure.unit_multiplier <= 0
            or structure.period_end > structure.report.period_end
            or structure.period_kind not in ('annual', 'quarter', 'half_year', 'ytd')
            or structure.accounting_scope not in ('consolidated', 'separate')
            or structure.coverage_status not in ('partial', 'complete')
            or not structure.accounting_basis or not structure.classification_basis):
        return False
    segments = list(structure.segments.all())
    if not segments:
        return False
    if structure.total_revenue is not None:
        if structure.total_revenue < 0 or not valid_evidence(structure.report_id, structure.total_evidence):
            return False
    for segment in segments:
        if (segment.revenue < 0 or segment.amount_precision not in ('exact', 'approximate')
                or (segment.case_id is not None and segment.case.company_id != structure.report.company_id)
                or not valid_evidence(structure.report_id, segment.evidence)
                or (segment.reported_share is not None and not 0 <= segment.reported_share <= 100)
                or (structure.total_revenue is not None and segment.revenue > structure.total_revenue)):
            return False
    if structure.coverage_status == 'complete':
        if (structure.total_revenue is None or structure.total_revenue <= 0
                or any(s.amount_precision != 'exact' for s in segments)
                or sum(s.revenue for s in segments) != structure.total_revenue):
            return False
    return True


def structure_output(structure):
    segments = list(structure.segments.all())
    total = structure.total_revenue
    items = []
    for segment in segments:
        # Ratios require an exact, directly sourced denominator and numerator.
        share = (segment.revenue / total * 100 if total and total > 0
                 and segment.amount_precision == 'exact' else None)
        items.append({
            'label': segment.label, 'comparable_key': segment.comparable_key or None,
            'case_id': (segment.case_id if segment.case_id and segment.case.is_active
                        and segment.case.review_status == 'approved' else None),
            'revenue': str(segment.revenue),
            'revenue_base_units': str(segment.revenue * structure.unit_multiplier),
            'amount_precision': segment.amount_precision,
            'reported_share': str(segment.reported_share) if segment.reported_share is not None else None,
            'calculated_share': str(share.quantize(Decimal('0.0001'))) if share is not None else None,
            'evidence': segment.evidence,
        })
    # The largest disclosed segment need not be the largest business overall.
    ordered = sorted(segments, key=lambda row: (-row.revenue, row.label))
    return {
        'id': structure.pk, 'report_id': structure.report_id,
        'rcept_no': structure.report.rcept_no, 'source_url': structure.report.source_url,
        'period_start': structure.period_start.isoformat(), 'period_end': structure.period_end.isoformat(),
        'period_kind': structure.period_kind, 'accounting_scope': structure.accounting_scope,
        'accounting_basis': structure.accounting_basis,
        'classification_basis': structure.classification_basis,
        'coverage_status': structure.coverage_status,
        'currency': structure.currency, 'unit_multiplier': structure.unit_multiplier,
        'total_revenue': str(total) if total is not None else None,
        'total_evidence': structure.total_evidence, 'segments': items,
        'largest_disclosed_segment': ordered[0].label if ordered else None,
        'dominant_segment': (ordered[0].label if ordered and structure.coverage_status == 'complete'
                             and (len(ordered) == 1 or ordered[0].revenue > ordered[1].revenue) else None),
        'warning': '공개된 부문 중 최대 매출이며 전체 주력 사업·확장 성과를 단정하지 않습니다.',
    }


def compare_structures(before, after):
    reasons = []
    for field in ('period_kind', 'accounting_scope', 'accounting_basis',
                  'classification_basis', 'currency'):
        if getattr(before, field) != getattr(after, field):
            reasons.append(field + '_mismatch')
    if before.report.company_id != after.report.company_id:
        reasons.append('company_mismatch')
    if after.period_start <= before.period_end:
        reasons.append('overlapping_or_reversed_periods')
    # Annual vs annual is insufficient if fiscal-year lengths differ substantially.
    if abs((before.period_end - before.period_start).days
           - (after.period_end - after.period_start).days) > 1:
        reasons.append('period_duration_mismatch')
    if reasons:
        return {'comparable': False, 'reasons': reasons, 'segments': []}
    previous = {s.comparable_key: s for s in before.segments.all() if s.comparable_key}
    if len(previous) != sum(bool(s.comparable_key) for s in before.segments.all()):
        return {'comparable': False, 'reasons': ['ambiguous_segment_mapping'], 'segments': []}
    current = [s for s in after.segments.all() if s.comparable_key]
    if len({s.comparable_key for s in current}) != len(current):
        return {'comparable': False, 'reasons': ['ambiguous_segment_mapping'], 'segments': []}
    results = []
    for segment in current:
        old = previous.get(segment.comparable_key)
        if not old or old.amount_precision != 'exact' or segment.amount_precision != 'exact':
            continue
        a = old.revenue * before.unit_multiplier
        b = segment.revenue * after.unit_multiplier
        results.append({'comparable_key': segment.comparable_key,
                        'before_label': old.label, 'after_label': segment.label,
                        'before_revenue_base_units': str(a), 'after_revenue_base_units': str(b),
                        'change_percent': str(((b - a) / a * 100).quantize(Decimal('0.0001'))) if a > 0 else None})
    return {'comparable': bool(results), 'reasons': [] if results else ['no_reviewed_segment_mapping'],
            'segments': results,
            'warning': '매출 변화는 해당 확장 사업의 인과 효과나 향후 성공 확률이 아닙니다.'}
