"""Exact historical matching and source-checked expansion cases; no AI ranking."""

from collections import Counter
from datetime import date
import calendar
import hashlib
import math
import re

from accounts.models import MemberCompanyProfile
from industry_radar.case_drafts import planned_schedule_date
from industry_radar.models import (
    BusinessCase, BusinessReport, CaseObservation, CompanySnapshot, SourceBlock,
)
from industry_radar.report_selection import selected_report_ids
from .models import MemberAnalysis
from .services import MemberAIError, hashed, profile_hash
from .suitability import VERSION as SUITABILITY_VERSION, assess_suitability, priority
from .direction_proposals import VERSION as DIRECTION_VERSION, build_direction


ALGORITHM = 'cosine-business-product-capability-v3'
STAGES = {
    'planned', 'research', 'development', 'commercialized', 'production_supply',
    'revenue_generating', 'expanding', 'withdrawn', 'unknown',
}


def cosine(left, right):
    if len(left) != 1536 or len(right) != 1536:
        raise ValueError('dimension_mismatch')
    if any(not math.isfinite(float(value)) for value in [*left, *right]):
        raise ValueError('invalid_vector')
    left_norm = math.sqrt(sum(float(value) ** 2 for value in left))
    right_norm = math.sqrt(sum(float(value) ** 2 for value in right))
    if not left_norm or not right_norm:
        raise ValueError('zero_vector')
    value = sum(float(a) * float(b) for a, b in zip(left, right)) / (left_norm * right_norm)
    return max(-1.0, min(1.0, value))


def date_window(value):
    if not isinstance(value, dict):
        return None
    text, precision = value.get('value'), value.get('precision')
    patterns = {'year': r'\d{4}', 'month': r'\d{4}-\d{2}', 'day': r'\d{4}-\d{2}-\d{2}'}
    if precision not in patterns or not isinstance(text, str) or not re.fullmatch(patterns[precision], text):
        return None
    try:
        if precision == 'year' and isinstance(text, str) and len(text) == 4:
            year = int(text)
            return date(year, 1, 1), date(year, 12, 31)
        if precision == 'month' and isinstance(text, str) and len(text) == 7:
            year, month = map(int, text.split('-'))
            return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
        if precision == 'day':
            day = date.fromisoformat(text)
            return day, day
    except (ValueError, TypeError):
        return None
    return None


def own_analysis(user, analysis_id=None, expected_hash=None):
    profile = MemberCompanyProfile.objects.filter(user=user).first()
    if not profile:
        raise MemberAIError('company_profile_required', '회사 정보를 먼저 입력해 주세요.')
    current_hash = profile_hash(profile)
    if expected_hash is not None and expected_hash != current_hash:
        raise MemberAIError('profile_changed', '변경된 회사 정보를 다시 확인해 주세요.')
    analyses = profile.analyses.all()
    if analysis_id is not None:
        analysis = analyses.filter(pk=analysis_id).first()
        if not analysis:
            raise MemberAIError('not_found', '분석 결과를 찾을 수 없습니다.', 404)
    else:
        analysis = analyses.filter(profile_hash=current_hash).order_by('-created_at', '-pk').first()
    if (not analysis or analysis.profile_hash != current_hash
            or analysis.status != MemberAnalysis.Status.READY
            or analysis.embedding is None or analysis.embedding_dimensions != 1536):
        raise MemberAIError('profile_analysis_required', '우리 회사 특징 분석을 먼저 완료해 주세요.')
    try:
        cosine(analysis.embedding, analysis.embedding)
    except (ValueError, TypeError, OverflowError):
        raise MemberAIError('profile_analysis_required', '비교용 벡터를 다시 확인해 주세요.') from None
    if hashlib.sha256(analysis.feature_text.encode()).hexdigest() != analysis.feature_hash:
        raise MemberAIError('profile_analysis_required', '특징 정보의 버전을 다시 확인해 주세요.')
    return profile, analysis


def catalog_summary(company_id=None):
    snapshots = CompanySnapshot.objects.filter(review_status='approved', is_active=True)
    cases = BusinessCase.objects.filter(review_status='approved', is_active=True)
    reports = BusinessReport.objects.all()
    if company_id:
        snapshots = snapshots.filter(report__company_id=company_id)
        cases = cases.filter(company_id=company_id)
        reports = reports.filter(company_id=company_id)
    return {
        'collected_companies': reports.values('company_id').distinct().count(),
        'collected_reports': reports.count(),
        'approved_snapshots': snapshots.count(),
        'pending_snapshots': CompanySnapshot.objects.filter(
            **({'report__company_id': company_id} if company_id else {}),
            review_status__in=['pending', 'review_required', 'machine_valid'],
        ).count(),
        'approved_cases': cases.count(),
        'pending_cases': BusinessCase.objects.filter(
            **({'company_id': company_id} if company_id else {}),
            review_status__in=['pending', 'review_required', 'machine_valid'],
        ).count(),
    }


def citations_for(observation):
    """Only literal citations in the observation's active, ready source blocks."""
    if not isinstance(observation.evidence, list) or not observation.evidence:
        return []
    ids = [proof.get('source_block_id') for proof in observation.evidence
           if isinstance(proof, dict) and type(proof.get('source_block_id')) is int]
    blocks = {block.pk: block for block in SourceBlock.objects.filter(
        pk__in=ids, report=observation.report, review_state='ready',
        parser_version=observation.report.active_parser_version,
    )}
    citations = []
    for proof in observation.evidence:
        if not isinstance(proof, dict) or type(proof.get('source_block_id')) is not int:
            return []
        block = blocks.get(proof.get('source_block_id'))
        quote = proof.get('quote')
        if (not block or not isinstance(quote, str) or not quote.strip()
                or len(quote) > 1000 or quote not in block.text
                or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256):
            return []
        start = block.text.index(quote)
        end = start + len(quote)
        excerpt_start = max(0, start - 180)
        excerpt_end = min(len(block.text), end + 180)
        citations.append({
            'source_block_id': block.pk, 'quote': quote,
            'rcept_no': observation.report.rcept_no,
            'fiscal_year': observation.report.fiscal_year,
            'section_path': block.section_path, 'source_url': observation.report.source_url,
            'start': start, 'end': end,
            'excerpt': {
                'before': block.text[excerpt_start:start], 'highlight': quote,
                'after': block.text[end:excerpt_end],
                'start': excerpt_start, 'end': excerpt_end,
                'leading_omitted': excerpt_start > 0,
                'trailing_omitted': excerpt_end < len(block.text),
            },
        })
    return citations


def normalize(text):
    return ''.join(str(text).casefold().split())


def already_in_profile(analysis, case):
    values = [normalize(item.get('value', ''))
              for key in ('current_business', 'products_services')
              for item in analysis.facts.get(key, [])]
    canonical_tags = case.canonical_tags if isinstance(case.canonical_tags, list) else []
    tags = [normalize(tag) for tag in [case.expansion_business, *canonical_tags]
            if isinstance(tag, str) and len(normalize(tag)) >= 2]
    return any(tag in value for tag in tags for value in values)


def compute_recommendations(profile, analysis, params):
    as_of = params['as_of']
    versions = selected_report_ids(as_of)
    snapshots = CompanySnapshot.objects.filter(
        report_id__in=versions, report__fiscal_year__in=params['candidate_years'],
        review_status='approved', is_active=True,
    ).select_related('report__company').order_by('pk')
    if params.get('company_id'):
        snapshots = snapshots.filter(report__company_id=params['company_id'])
    excluded = Counter()
    best, signatures = {}, []
    source_count = 0
    for snapshot in snapshots:
        source_count += 1
        report = snapshot.report
        if profile.company_id == report.company_id:
            excluded['self_company'] += 1
            continue
        if (snapshot.embedding is None or snapshot.embedding_dimensions != 1536
                or snapshot.embedding_model != analysis.embedding_model):
            excluded['embedding_unavailable_or_incompatible'] += 1
            continue
        if hashlib.sha256(snapshot.feature_text.encode()).hexdigest() != snapshot.embedding_input_hash:
            excluded['feature_hash_mismatch'] += 1
            continue
        try:
            score = cosine(analysis.embedding, snapshot.embedding)
        except (ValueError, TypeError, OverflowError):
            excluded['invalid_vector'] += 1
            continue
        signatures.append({
            'id': snapshot.pk, 'key': snapshot.processing_key,
            'features': snapshot.embedding_input_hash, 'score': score,
            'report': report.pk, 'year': report.fiscal_year,
        })
        previous = best.get(report.company_id)
        # Preserve full precision for ranking; round only public output.
        if previous is None or (-score, report.fiscal_year, snapshot.pk) < (
            -previous[0], previous[1].report.fiscal_year, previous[1].pk,
        ):
            best[report.company_id] = (score, snapshot)
    ranked = sorted(best.values(), key=lambda value: (
        -value[0], value[1].report.fiscal_year, value[1].report.company.corp_code,
    ))
    similar = []
    candidates = []
    case_signatures = []
    risks = []
    for score, snapshot in ranked[:params['limit']]:
        report = snapshot.report
        similar.append({
            'company_id': report.company_id, 'name': report.company.name,
            'corp_code': report.company.corp_code, 'matched_year': report.fiscal_year,
            'snapshot_id': snapshot.pk, 'rcept_no': report.rcept_no,
            'source_url': report.source_url, 'similarity_score': round(score, 6),
            'past_business': snapshot.feature_text,
            'reason': '정제 사업·제품 문장 유사도 기반이며 구체 기술 전이 가능성은 미확인입니다.',
        })
        observations = CaseObservation.objects.filter(
            case__company_id=report.company_id, case__review_status='approved',
            case__is_active=True, review_status='approved', report_id__in=versions,
            report__company_id=report.company_id,
            report__fiscal_year__gt=report.fiscal_year,
        ).select_related('case', 'report').order_by('-report__filed_at', '-pk')
        grouped = {}
        for observation in observations:
            case = observation.case
            if not observation.report.active_parser_version:
                excluded['parser_not_approved'] += 1
                continue
            evidence = citations_for(observation)
            if not evidence:
                excluded['invalid_case_evidence'] += 1
                continue
            stage = observation.stage if observation.stage in STAGES else 'unknown'
            # Older reviewed rows may still store a planned schedule as event_date.
            # A scheduled date never proves a later event actually happened.
            planned_date = (observation.validation.get('planned_event_date')
                            or observation.event_date) if stage == 'planned' else None
            planned_date = (planned_schedule_date(planned_date['value'], observation.evidence)
                            if date_window(planned_date) else None)
            window = date_window(observation.event_date) if stage != 'planned' else None
            if window and window[1] <= report.period_end:
                excluded['event_not_subsequent'] += 1
                continue
            subsequent = 'confirmed' if window and window[0] > report.period_end else 'unknown'
            if window and window[0] > as_of:
                subsequent = 'unknown'
                if stage not in ('planned', 'research', 'development', 'unknown'):
                    excluded['future_actual_event'] += 1
                    continue
            if already_in_profile(analysis, case):
                excluded['already_in_provided_profile'] += 1
                continue
            item = {
                'observation_id': observation.pk, 'product': observation.product_label,
                'stage': stage, 'event_date': observation.event_date if window else None,
                'planned_event_date': planned_date,
                'observed_year': observation.report.fiscal_year,
                'observed_at': observation.report.filed_at.isoformat(),
                'subsequent_event': subsequent, 'summary': observation.summary,
                'evidence': evidence,
            }
            case_signatures.append({
                'case': case.pk, 'title': case.title, 'tags': case.canonical_tags,
                'subject': case.subject, 'observation': item,
                'expansion': case.expansion_business,
            })
            if case.pk not in grouped:
                grouped[case.pk] = {
                    'candidate_key': f'{snapshot.pk}:{case.pk}',
                    'company_id': report.company_id, 'company_name': report.company.name,
                    'matched_year': report.fiscal_year, 'snapshot_id': snapshot.pk,
                    'case_id': case.pk, 'title': case.title,
                    'expansion_business': case.expansion_business,
                    'subject': case.subject, 'similarity_score': round(score, 6),
                    '_score': score, '_case_key': case.case_key,
                    'novelty': 'unknown', 'timeline': [],
                    'explanation': {'status': 'not_requested', 'facts': [],
                                    'inference': None, 'unknowns': [], 'evidence': []},
                }
            grouped[case.pk]['timeline'].append(item)
        for candidate in grouped.values():
            candidate['timeline'].sort(key=lambda item: (
                item['observed_year'], item['observation_id'],
            ))
            latest = candidate['timeline'][-1]
            candidate['latest_stage'] = latest['stage']
            candidate['suitability'] = assess_suitability(profile, analysis, candidate)
            candidate['direction_proposal'] = build_direction(candidate)
            if latest['stage'] == 'withdrawn':
                risks.append(candidate)
            else:
                candidates.append(candidate)
    def candidate_order(item):
        # ISO timestamps are normalized to UTC by Django on load.
        latest = max(row['observed_at'] for row in item['timeline'])
        from datetime import datetime
        return (*priority(item), -item['_score'],
                -datetime.fromisoformat(latest).timestamp(), item['_case_key'])

    candidates.sort(key=candidate_order)
    risks.sort(key=candidate_order)
    for item in [*candidates, *risks]:
        item.pop('_score')
        item.pop('_case_key')
    # Conservative grouping: exact normalized expansion labels only. Keep
    # every supporting company/case rather than claiming independent success.
    grouped_candidates = {}
    for item in candidates:
        label = normalize(item['expansion_business'])
        key = label if len(label) >= 4 else item['candidate_key']
        if key in grouped_candidates:
            grouped_candidates[key]['supporting_cases'].append(item)
        else:
            item['supporting_cases'] = []
            grouped_candidates[key] = item
    candidates = list(grouped_candidates.values())
    limit = params['limit']
    warnings = []
    if len(similar) < limit:
        warnings.append({'code': 'small_sample', 'message': '비교 가능한 기업이 적습니다.'})
    if not candidates:
        warnings.append({'code': 'no_eligible_cases', 'message': '조건에 맞는 검토된 확장 사례가 없습니다.'})
    related_count = sum(c['suitability']['level'] != 'unknown' for c in candidates)
    if candidates and not related_count:
        warnings.append({'code': 'suitability_unconfirmed',
                         'message': '현재 입력과 연결할 역량 근거가 부족합니다. 아래 사례는 참고 자료이며 적합한 진출 분야로 확인되지 않았습니다.'})
    if not profile.company_id:
        warnings.append({'code': 'self_company_unlinked', 'message': '공시 기업과 자사 연결이 없어 자사 판별에 한계가 있습니다.'})
    warnings.append({'code': 'novelty_unknown', 'message': '입력에 없는 사업도 자사에 신규인지 추가 확인이 필요합니다.'})
    query = {
        'source': 'member_profile', 'analysis_id': analysis.pk,
        'profile_hash': profile_hash(profile), 'as_of': as_of.isoformat(),
        'candidate_years': params['candidate_years'], 'company_id': params.get('company_id'),
        'limit': limit,
    }
    data_key = hashed({
        'query': query, 'algorithm': ALGORITHM, 'grouping': 'exact-expansion-label-v1',
        'member_vector': analysis.feature_hash,
        'suitability_version': SUITABILITY_VERSION, 'member_facts': analysis.facts,
        'direction_version': DIRECTION_VERSION,
        'snapshots': signatures, 'cases': case_signatures, 'excluded': dict(excluded),
    })
    response = {
        'status': ('ready' if similar else 'no_candidates') if source_count else 'data_pending', 'query': query,
        'algorithm_version': ALGORITHM, 'data_version': data_key,
        'suitability_version': SUITABILITY_VERSION,
        'direction_version': DIRECTION_VERSION,
        'suitability_summary': {'related_candidate_count': related_count,
                                'status': 'related' if related_count else 'unconfirmed' if candidates else 'no_cases'},
        'grouping_version': 'exact-expansion-label-v1',
        'eligible_company_count': len(similar), 'similar_companies': similar[:limit],
        'results': [], 'unknown_novelty_results': candidates[:limit],
        'risk_cases': risks[:limit],
        'excluded': [{'code': code, 'count': count} for code, count in sorted(excluded.items())],
        'warnings': warnings, 'cache_hit': False,
    }
    return response
