"""Explicit draft corrections with stale-data protection and retained provenance."""

import hashlib
import json

from django.db import transaction
from django.utils import timezone

from .models import BusinessCase, CaseObservation


DRAFT_STATUSES = ('pending', 'review_required', 'machine_valid')


class CaseReviewError(Exception):
    pass


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    default=str).encode()).hexdigest()


def review_plan(source_id, target_id):
    if source_id == target_id:
        raise CaseReviewError('SAME_CASE')
    cases = list(BusinessCase.objects.filter(pk__in=[source_id, target_id]).order_by('pk'))
    if len(cases) != 2:
        raise CaseReviewError('CASE_NOT_FOUND')
    source = next(c for c in cases if c.pk == source_id)
    target = next(c for c in cases if c.pk == target_id)
    if source.company_id != target.company_id:
        raise CaseReviewError('DIFFERENT_COMPANY')
    if source.subject.get('type') != target.subject.get('type'):
        raise CaseReviewError('DIFFERENT_SUBJECT_SCOPE')
    if any(c.is_active or c.review_status not in DRAFT_STATUSES for c in cases):
        raise CaseReviewError('ONLY_INACTIVE_DRAFTS')
    observations = list(CaseObservation.objects.filter(
        case_id__in=[source_id, target_id],
    ).select_related('report').order_by('pk'))
    if any(o.review_status not in DRAFT_STATUSES for o in observations):
        raise CaseReviewError('REVIEWED_OBSERVATION_PROTECTED')
    source_rows = [o for o in observations if o.case_id == source_id]
    if not source_rows:
        raise CaseReviewError('NO_SOURCE_OBSERVATIONS')
    if any(o.report.company_id != source.company_id for o in observations):
        raise CaseReviewError('OBSERVATION_COMPANY_MISMATCH')
    target_keys = {(o.report_id, o.event_key) for o in observations if o.case_id == target_id}
    if any((o.report_id, o.event_key) in target_keys for o in source_rows):
        raise CaseReviewError('OBSERVATION_KEY_COLLISION')
    # Include full mutable values so an intervening review cannot be overwritten.
    state = {'cases': [dict(c.__dict__) for c in cases],
             'observations': [dict(o.__dict__) for o in observations]}
    for row in [*state['cases'], *state['observations']]:
        row.pop('_state', None)
    return {
        'source_case_id': source_id, 'target_case_id': target_id,
        'source_title': source.title, 'target_title': target.title,
        'expected_hash': fingerprint(state),
        'observation_ids': [o.pk for o in source_rows],
        'auto_approval': False,
    }


@transaction.atomic
def link_draft_cases(source_id, target_id, expected_hash, reason):
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        raise CaseReviewError('REVIEW_REASON_REQUIRED')
    # Stable lock ordering; approval/date/link reviewers must recheck the same rows.
    list(BusinessCase.objects.select_for_update().filter(
        pk__in=[source_id, target_id],
    ).order_by('pk'))
    list(CaseObservation.objects.select_for_update().filter(
        case_id__in=[source_id, target_id],
    ).order_by('pk'))
    plan = review_plan(source_id, target_id)
    if expected_hash != plan['expected_hash']:
        raise CaseReviewError('STALE_REVIEW_PLAN')
    for observation in CaseObservation.objects.filter(pk__in=plan['observation_ids']):
        validation = dict(observation.validation)
        history = list(validation.get('case_link_history', []))
        history.append({'source_case_id': source_id, 'target_case_id': target_id,
                        'reason': reason.strip(), 'at': timezone.now().isoformat(),
                        'expected_hash': expected_hash})
        validation['case_link_history'] = history
        observation.case_id = target_id
        observation.validation = validation
        observation.save(update_fields=['case', 'validation'])
    target = BusinessCase.objects.get(pk=target_id)
    years = list(CaseObservation.objects.filter(case=target).values_list('report__fiscal_year', flat=True))
    target.first_observed_fiscal_year = min(years)
    target.save(update_fields=['first_observed_fiscal_year'])
    # Original case, source snapshots, evidence and review status are retained.
    return plan
