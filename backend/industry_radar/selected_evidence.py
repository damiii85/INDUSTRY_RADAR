"""Apply a bounded, explicitly reviewed public-source selection."""

from datetime import date
from decimal import Decimal
import hashlib
import json
import re

from django.conf import settings
from django.core.serializers import serialize
from django.db import transaction
from django.utils import timezone

from benchmark.recommendations import STAGES, cosine, date_window
from .analysis import FIELDS, digest, validate_result, write_record
from .models import (
    BusinessCase, BusinessReport, CaseObservation, CompanySnapshot,
    RevenueSegment, RevenueStructure, SourceBlock,
)
from .parsing import PARSER_VERSION, extract_blocks
from .revenue import valid_structure
from .services import DartError


def prepare_selection(manifest):
    if (manifest.get('version') != 'source-reviewed-selection-v1'
            or not 1 <= len(manifest['snapshots']) <= 10
            or not 1 <= len(manifest['cases']) <= 12
            or len(manifest.get('revenues', [])) > 4):
        raise DartError('SELECTION_INVALID_SCOPE')
    raw_blocks, checked = {}, {}

    def check(proof):
        signature = digest(proof)
        if signature in checked:
            return checked[signature]
        report = BusinessReport.objects.select_related('company').get(
            rcept_no=proof['receipt'], is_current=True, is_withdrawn=False,
            filed_at__date__lte=timezone.localdate(),
        )
        if report.active_parser_version not in (None, '', PARSER_VERSION):
            raise DartError('SELECTION_OTHER_PARSER_ACTIVE')
        block = SourceBlock.objects.get(
            report=report, parser_version=PARSER_VERSION,
            block_key=proof['block_key'], review_state='ready',
            text_sha256=proof['text_sha256'],
        )
        quote = proof['quote']
        if (not isinstance(quote, str) or not quote.strip()
                or len(quote) > 1000 or quote not in block.text
                or hashlib.sha256(block.text.encode()).hexdigest()
                != block.text_sha256):
            raise DartError('SELECTION_INVALID_QUOTE')
        if report.pk not in raw_blocks:
            root = (settings.BASE_DIR.parent / 'data/raw').resolve()
            path = (root / report.raw_path).resolve()
            if not path.is_relative_to(root):
                raise DartError('SELECTION_UNSAFE_RAW_PATH')
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != report.raw_sha256:
                raise DartError('SELECTION_RAW_HASH_MISMATCH')
            raw_blocks[report.pk] = {
                row['block_key']: row for row in extract_blocks(raw)
            }
        original = raw_blocks[report.pk].get(block.block_key)
        if (not original or original['text'] != block.text
                or original['table_data'] != block.table_data
                or original['review_state'] != 'ready'):
            raise DartError('SELECTION_REPARSE_MISMATCH')
        checked[signature] = block
        return block

    snapshots = []
    for item in manifest['snapshots']:
        blocks = [check(p) for p in item['proofs']]
        report = blocks[0].report
        if any(b.report_id != report.pk for b in blocks):
            raise DartError('SELECTION_SNAPSHOT_CROSS_REPORT')
        facts = {field: [] for field in FIELDS}
        facts['main_business'] = [{
            'value': item['feature'], 'stage': item.get('stage', 'unknown'),
            'subject': item['subject'], 'subject_name': report.company.name,
            'event_date': None,
            'evidence': [dict(source_block_id=b.pk, quote=p['quote'])
                         for b, p in zip(blocks, item['proofs'])],
        }]
        pack = dict(
            corp_code=report.company.corp_code, rcept_no=report.rcept_no,
            fiscal_year=report.fiscal_year, parser_version=PARSER_VERSION,
            coverage='manually_reviewed_existing_business_excerpt',
            passages=[dict(source_block_id=b.pk, text=b.text,
                           text_sha256=b.text_sha256, char_start=0,
                           char_end=len(b.text), section_path=b.section_path)
                      for b in blocks],
        )
        validation = validate_result(facts, pack)
        snapshots.append(dict(item=item, report=report, facts=facts,
                              pack=pack, validation=validation))
    cases = []
    for case in manifest['cases']:
        observations = []
        for item in case['observations']:
            blocks = [check(p) for p in item['proofs']]
            report = blocks[0].report
            if (report.company.corp_code != case['corp_code']
                    or any(b.report_id != report.pk for b in blocks)
                    or report.rcept_no != item['receipt']
                    or item['stage'] not in STAGES):
                raise DartError('SELECTION_CASE_SCOPE_MISMATCH')
            event_date = item.get('event_date')
            if event_date is not None:
                window = date_window(event_date)
                if (not window or window[0] > report.period_end
                        or event_date['precision'] != 'year'
                        or event_date['value'] + '년' not in
                        ' '.join(p['quote'] for p in item['proofs'])):
                    raise DartError('SELECTION_EVENT_DATE_NOT_SOURCED')
            observations.append(dict(item=item, report=report, evidence=[
                dict(source_block_id=b.pk, quote=p['quote'])
                for b, p in zip(blocks, item['proofs'])
            ]))
        cases.append(dict(item=case, observations=observations))
    revenues = []
    for item in manifest.get('revenues', []):
        block = check(item['proof'])
        quote = item['proof']['quote']
        if (item['year'] != block.report.fiscal_year
                or '연결재무제표 기준' not in quote):
            raise DartError('SELECTION_REVENUE_SCOPE_MISMATCH')
        for segment in item['segments']:
            amount = Decimal(segment['amount'])
            binding = (re.escape(segment['label']) + r'\s*'
                       + re.escape(format(amount, ',')) + r'억원\(매출비중\s*'
                       + re.escape(segment['reported_share']) + r'%\)')
            if (not amount.is_finite() or amount < 0
                    or not re.search(binding, quote)):
                raise DartError('SELECTION_REVENUE_VALUE_MISMATCH')
        revenues.append(dict(item=item, block=block))
    return dict(snapshots=snapshots, cases=cases, revenues=revenues,
                checked_blocks=list({b.pk: b for b in checked.values()}.values()))


def apply_selection(manifest, prepared, client):
    directory = settings.BASE_DIR.parent / 'data/processed/selected-evidence'
    directory = directory / digest(manifest)
    directory.mkdir(parents=True, exist_ok=True)
    compatible = set(CompanySnapshot.objects.filter(
        review_status='approved', is_active=True,
    ).values_list('embedding_model', flat=True))
    if compatible and client.embedding_model not in compatible:
        raise DartError('SELECTION_EMBEDDING_MODEL_MISMATCH')
    calls = 0
    for row in prepared['snapshots']:
        feature = row['item']['feature']
        key = digest(dict(feature=feature, model=client.embedding_model))
        path = directory / f'{key}-embedding.json'
        if path.exists():
            vector = json.loads(path.read_text(encoding='utf-8'))['vector']
        else:
            existing = CompanySnapshot.objects.filter(
                report=row['report'], feature_text=feature,
                embedding_model=client.embedding_model,
                embedding_input_hash=hashlib.sha256(feature.encode()).hexdigest(),
                review_status='approved', is_active=True,
            ).exclude(embedding=None).first()
            if existing:
                vector = list(existing.embedding)
                usage = {'cache': 'approved_public_snapshot'}
            else:
                vector, usage = client.embed(feature)
                calls += 1
            cosine(vector, vector)
            write_record(path, dict(vector=vector, usage=usage))
        cosine(vector, vector)
        row['vector'] = vector
    fresh = prepare_selection(manifest)
    if [digest(row['pack']) for row in fresh['snapshots']] != [
            digest(row['pack']) for row in prepared['snapshots']]:
        raise DartError('SELECTION_SOURCE_CHANGED')
    review = dict(
        method='manual_source_review', reviewed_at=timezone.now().isoformat(),
        authorization='session_user_requested_business_supply_revenue_selection',
        limits=['not_full_report_approval', 'issuer_disclosure_not_independent',
                'not_independent_recommendation_accuracy',
                'no_product_revenue_attribution_without_direct_evidence'],
    )
    result = dict(snapshot_ids=[], case_ids=[], observation_ids=[],
                  revenue_ids=[], embedding_calls=calls)
    with transaction.atomic():
        reports = {b.report_id: b.report for b in prepared['checked_blocks']}
        for pk in sorted(reports):
            report = BusinessReport.objects.select_for_update().get(pk=pk)
            before = directory / f'before-report-{pk}.json'
            if not before.exists():
                before.write_text(serialize('json', [report]), encoding='utf-8')
            if report.active_parser_version not in (None, '', PARSER_VERSION):
                raise DartError('SELECTION_SOURCE_CHANGED')
            report.active_parser_version = PARSER_VERSION
            report.save(update_fields=['active_parser_version'])
        for row in prepared['snapshots']:
            feature, report = row['item']['feature'], row['report']
            key = digest(dict(facts=row['facts'], pack=row['pack'],
                              model=client.embedding_model,
                              method='source-reviewed-selection-v1'))
            if CompanySnapshot.objects.filter(
                    report=report, review_status='approved', is_active=True,
            ).exclude(processing_key=key).exists():
                raise DartError('SELECTION_EXISTING_ACTIVE_SNAPSHOT')
            snapshot, _ = CompanySnapshot.objects.get_or_create(
                report=report, processing_key=key, defaults=dict(
                    facts=row['facts'], feature_text=feature,
                    feature_parts={'main_business': [feature]},
                    validation={**row['validation'], 'input': row['pack'],
                                'semantic_review': 'reviewed', 'manual_review': review},
                    llm_model='manual-source-review-no-extraction',
                    prompt_version='manual-review-v1', schema_version='company-facts-v1',
                    review_status='approved', is_active=True, reviewed_at=timezone.now(),
                    embedding=row['vector'], embedding_model=client.embedding_model,
                    embedding_dimensions=len(row['vector']),
                    embedding_input_hash=hashlib.sha256(feature.encode()).hexdigest(),
                    embedded_at=timezone.now(),
                ),
            )
            if (snapshot.facts != row['facts'] or snapshot.feature_text != feature
                    or snapshot.review_status != 'approved' or not snapshot.is_active
                    or snapshot.embedding_model != client.embedding_model
                    or snapshot.embedding_input_hash
                    != hashlib.sha256(feature.encode()).hexdigest()):
                raise DartError('SELECTION_PERSISTED_SELECTION_DIFFERS')
            result['snapshot_ids'].append(snapshot.pk)
        for row in prepared['cases']:
            item = row['item']
            report = row['observations'][0]['report']
            case, _ = BusinessCase.objects.get_or_create(
                company=report.company, case_key=item['case_key'], defaults=dict(
                    title=item['title'], existing_business=item['existing_business'],
                    expansion_business=item['expansion_business'],
                    subject={'type': 'parent', 'name': report.company.name},
                    first_observed_fiscal_year=report.fiscal_year,
                    review_status='approved', is_active=True,
                ),
            )
            if (case.title != item['title'] or not case.is_active
                    or case.review_status != 'approved'
                    or case.expansion_business != item['expansion_business']
                    or case.existing_business != item['existing_business']):
                raise DartError('SELECTION_PERSISTED_SELECTION_DIFFERS')
            result['case_ids'].append(case.pk)
            for observation in row['observations']:
                values = observation['item']
                event, _ = CaseObservation.objects.get_or_create(
                    case=case, report=observation['report'],
                    event_key=values['event_key'], defaults=dict(
                        product_label=values['product_label'], change_kind='business_changes',
                        stage=values['stage'], event_date=values['event_date'],
                        production_confirmed=values['production_confirmed'],
                        revenue_confirmed=values['revenue_confirmed'],
                        summary=values['summary'], evidence=observation['evidence'],
                        validation={'manual_review': review,
                                    'company_revenue_is_not_expansion_product_revenue': True},
                        review_status='approved', reviewed_at=timezone.now(),
                    ),
                )
                if (event.stage != values['stage']
                        or event.evidence != observation['evidence']
                        or event.event_date != values['event_date']
                        or event.production_confirmed != values['production_confirmed']
                        or event.revenue_confirmed != values['revenue_confirmed']
                        or event.review_status != 'approved'):
                    raise DartError('SELECTION_PERSISTED_SELECTION_DIFFERS')
                result['observation_ids'].append(event.pk)
        for row in prepared['revenues']:
            item, block = row['item'], row['block']
            structure, _ = RevenueStructure.objects.get_or_create(
                report=block.report, period_start=date(item['year'], 1, 1),
                period_end=date(item['year'], 12, 31), period_kind='annual',
                accounting_scope='consolidated', currency='KRW',
                accounting_basis='K-IFRS_reported_rounded_KRW_100m',
                classification_basis='equipment_LTSA_rounded_total_not_exact',
                defaults=dict(coverage_status='partial', unit_multiplier=100000000,
                              total_revenue=None, input_hash=digest(item),
                              review_status='approved', reviewed_at=timezone.now()),
            )
            if (structure.input_hash != digest(item)
                    or structure.total_revenue is not None
                    or structure.unit_multiplier != 100000000
                    or structure.review_status != 'approved'):
                raise DartError('SELECTION_PERSISTED_SELECTION_DIFFERS')
            for segment in item['segments']:
                saved_segment, _ = RevenueSegment.objects.get_or_create(
                    structure=structure, label=segment['label'], defaults=dict(
                        revenue=Decimal(segment['amount']),
                        reported_share=Decimal(segment['reported_share']),
                        amount_precision='approximate',
                        evidence=[dict(source_block_id=block.pk,
                                       quote=item['proof']['quote'])],
                    ),
                )
                if (saved_segment.revenue != Decimal(segment['amount'])
                        or saved_segment.reported_share != Decimal(segment['reported_share'])
                        or saved_segment.amount_precision != 'approximate'
                        or saved_segment.case_id is not None):
                    raise DartError('SELECTION_PERSISTED_SELECTION_DIFFERS')
            if not valid_structure(structure):
                raise DartError('SELECTION_INVALID_REVENUE_STRUCTURE')
            result['revenue_ids'].append(structure.pk)
    result['review'] = review
    write_record(directory / 'result.json', result)
    return result
