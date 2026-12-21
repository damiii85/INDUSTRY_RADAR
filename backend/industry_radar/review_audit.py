"""Read-only review checks. Findings are review prompts, never approval."""

import hashlib

from .analysis import validate_result
from .ai_client import AIError
from .case_drafts import planned_schedule_date
from .models import CompanySnapshot, CaseObservation, SourceBlock


def case_link_suggestions():
    """Only identical distinctive quotes within a company/scope; still requires review."""
    buckets, pairs = {}, {}
    rows = CaseObservation.objects.filter(
        case__is_active=False, case__review_status='review_required',
        review_status='review_required',
    ).select_related('case', 'report').order_by('report__fiscal_year', 'pk')
    for row in rows:
        for proof in row.evidence:
            if not isinstance(proof, dict) or not isinstance(proof.get('quote'), str):
                continue
            quote = proof['quote'].strip()
            if len(quote) < 30:
                continue
            block = SourceBlock.objects.filter(
                pk=proof.get('source_block_id'), report=row.report, review_state='ready',
            ).first()
            if (not block or quote not in block.text
                    or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256):
                continue
            scope = row.case.subject.get('type')
            if scope not in ('parent', 'consolidated', 'group', 'subsidiary'):
                continue
            key = (row.case.company_id, scope, quote)
            for earlier in buckets.get(key, []):
                if earlier.case_id == row.case_id or earlier.report.fiscal_year == row.report.fiscal_year:
                    continue
                pair = (earlier.case_id, row.case_id)
                pairs.setdefault(pair, {
                    'target_case_id': earlier.case_id, 'source_case_id': row.case_id,
                    'target_title': earlier.case.title, 'source_title': row.case.title,
                    'shared_quote': quote, 'years': [earlier.report.fiscal_year, row.report.fiscal_year],
                    'requires_subject_identity_review': True, 'auto_linked': False,
                })
            buckets.setdefault(key, []).append(row)
    return list(pairs.values())


def audit_snapshot(snapshot):
    findings = []
    passages = snapshot.validation.get('input', {}).get('passages', [])
    try:
        validate_result(snapshot.facts, {'passages': passages, 'coverage': {}})
    except (AIError, KeyError, TypeError) as error:
        findings.append({'code': 'extraction_revalidation_failed',
                         'detail': str(error) if isinstance(error, AIError) else 'INVALID_INPUT'})
    for passage in passages:
        block = SourceBlock.objects.filter(pk=passage.get('source_block_id')).first()
        if (not block or block.report_id != snapshot.report_id
                or block.review_state != 'ready'
                or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256
                or not isinstance(passage.get('text'), str)
                or passage['text'] not in block.text):
            findings.append({'code': 'source_integrity_failed',
                             'source_block_id': passage.get('source_block_id')})
    return findings


def audit_observation(observation):
    findings = []
    if observation.case.company_id != observation.report.company_id:
        findings.append({'code': 'company_mismatch'})
    # This heuristic only flags review; signing a sale agreement does not prove completed withdrawal.
    quote = ' '.join(p.get('quote', '') for p in observation.evidence if isinstance(p, dict))
    if any(word in quote for word in ('매도', '매각', '철수', '중단')):
        findings.append({'code': 'possible_exit_review', 'stage': observation.stage,
                         'detail': '계약 체결·매각 완료·사업 철수를 구분해 검토'})
    if observation.event_date is None:
        findings.append({'code': 'event_date_unknown'})
    if observation.case.subject.get('type') in ('group', 'subsidiary', 'unknown'):
        findings.append({'code': 'subject_scope_review'})
    if observation.stage == 'planned':
        findings.append({'code': 'plan_is_not_execution'})
        claim = (getattr(observation, 'validation', {}).get('planned_event_date')
                 or observation.event_date)
        if claim and not planned_schedule_date(claim.get('value'), observation.evidence):
            findings.append({'code': 'planned_date_not_supported_by_quote'})
        if observation.event_date:
            findings.append({'code': 'planned_date_is_not_actual_event'})
    if observation.change_kind == 'business_changes':
        findings.append({'code': 'business_change_is_not_necessarily_new_business'})
    if observation.event_date:
        value = observation.event_date.get('value', '')
        if value[:4].isdigit() and int(value[:4]) < observation.report.fiscal_year:
            findings.append({'code': 'historical_event_in_later_report'})
    return findings


def dataset_audit():
    return {
        'read_only': True, 'auto_approval': False,
        'case_link_suggestions': case_link_suggestions(),
        'snapshots': [{'id': s.pk, 'receipt': s.report.rcept_no,
                       'status': s.review_status, 'findings': audit_snapshot(s)}
                      for s in CompanySnapshot.objects.select_related('report').order_by('pk')],
        'observations': [{'id': o.pk, 'case_id': o.case_id, 'receipt': o.report.rcept_no,
                          'status': o.review_status, 'findings': audit_observation(o)}
                         for o in CaseObservation.objects.select_related('case', 'report').order_by('pk')],
    }
