"""Prepare source-checked case drafts. Never grant human approval here."""

from datetime import datetime
import hashlib
import json
import re

from django.db import transaction

from .models import BusinessCase, CaseObservation, CompanySnapshot, SourceBlock
from .parsing import PARSER_VERSION


def event_date(value):
    if not isinstance(value, str):
        return None
    if not re.fullmatch(r'\d{4}(-\d{2}){0,2}', value):
        return None
    formats = {4: ('%Y', 'year'), 7: ('%Y-%m', 'month'), 10: ('%Y-%m-%d', 'day')}
    if len(value) not in formats:
        return None
    pattern, precision = formats[len(value)]
    try:
        datetime.strptime(value, pattern)
    except ValueError:
        return None
    return {'value': value, 'precision': precision}


def planned_schedule_date(value, evidence):
    """Only preserve a schedule if the supplied quote explicitly ties date to a plan."""
    parsed = event_date(value)
    if not parsed:
        return None
    parts = value.split('-')
    units = ('년', '월', '일')
    pattern = r'\s*'.join(str(int(part)) + r'\s*' + unit
                           for part, unit in zip(parts, units))
    for proof in evidence:
        quote = proof.get('quote', '')
        if not isinstance(quote, str):
            continue
        for sentence in re.split(r'[.。\n]', quote):
            match = re.search(pattern, sentence)
            if not match:
                continue
            tail = sentence[match.end():]
            plan = re.search(r'예정|계획|목표|양산을?\s*앞두고', tail)
            if plan and not re.search(r'설립|출범|완료|종결|체결|\d{4}\s*년', tail[:plan.start()]):
                return parsed
    return None


def prepare_case_drafts(snapshot_id):
    snapshot = CompanySnapshot.objects.select_related('report__company').get(pk=snapshot_id)
    report = snapshot.report
    supplied = {row['source_block_id']: row['text']
                for row in snapshot.validation.get('input', {}).get('passages', [])}
    rows, rejected = [], 0
    with transaction.atomic():
        for field in ('new_businesses', 'business_changes'):
            for fact in snapshot.facts.get(field, []):
                value = fact.get('value')
                proofs = fact.get('evidence', [])
                if not isinstance(value, str) or not value.strip() or not proofs:
                    rejected += 1
                    continue
                checked, remapped, valid = [], [], True
                for proof in proofs:
                    block_id, quote = proof.get('source_block_id'), proof.get('quote')
                    if type(block_id) is not int or not isinstance(quote, str) or not quote.strip():
                        valid = False
                        break
                    block = SourceBlock.objects.filter(
                        pk=block_id, report=report, review_state='ready',
                    ).first()
                    if (not block or quote not in supplied.get(block_id, '')
                            or quote not in block.text or len(quote) > 1000
                            or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256):
                        valid = False
                        break
                    checked.append({'source_block_id': block_id, 'quote': quote})
                    current = SourceBlock.objects.filter(
                        report=report, parser_version=PARSER_VERSION, block_key=block.block_key,
                        text_sha256=block.text_sha256, text=block.text, review_state='ready',
                    ).first()
                    if current:
                        remapped.append({'source_block_id': current.pk, 'quote': quote})
                if not valid:
                    rejected += 1
                    continue
                evidence = remapped if len(remapped) == len(checked) else checked
                subject = {'type': fact.get('subject', 'unknown'), 'name': fact.get('subject_name')}
                signature = json.dumps({'value': ''.join(value.casefold().split()),
                                        'subject': subject}, sort_keys=True, ensure_ascii=False)
                key = hashlib.sha256(signature.encode()).hexdigest()
                case, created_case = BusinessCase.objects.get_or_create(
                    company=report.company, case_key='ai-' + key[:32], defaults={
                        'title': value, 'existing_business': snapshot.feature_text,
                        'expansion_business': value, 'subject': subject,
                        'first_observed_fiscal_year': report.fiscal_year,
                        'review_status': 'review_required', 'is_active': False,
                    },
                )
                if (not case.is_active and case.review_status in ('pending', 'review_required', 'machine_valid')
                        and (case.first_observed_fiscal_year is None
                             or report.fiscal_year < case.first_observed_fiscal_year)):
                    case.first_observed_fiscal_year = report.fiscal_year
                    case.save(update_fields=['first_observed_fiscal_year'])
                # A reviewed link must survive regenerating the original snapshot's drafts.
                linked = next((row for row in CaseObservation.objects.filter(
                    report=report, event_key='ai-' + key,
                    case__company_id=report.company_id,
                ) if any(item.get('source_case_id') == case.pk
                         for item in row.validation.get('case_link_history', []))), None)
                if linked:
                    rows.append({'case': linked.case, 'observation': linked, 'created': False})
                    continue
                observation, created_observation = CaseObservation.objects.get_or_create(
                    case=case, report=report, event_key='ai-' + key, defaults={
                        'product_label': value, 'change_kind': field,
                        'stage': fact.get('stage', 'unknown'),
                        'event_date': (None if fact.get('stage') == 'planned'
                                       else event_date(fact.get('event_date'))),
                        'summary': value, 'evidence': evidence, 'review_status': 'review_required',
                        'validation': {
                            'source_snapshot_id': snapshot.pk, 'source_field': field,
                            'literal_quotes_checked': True, 'semantic_review': 'required',
                            'evidence_remapped_by_exact_text': evidence != checked,
                            'planned_event_date': (planned_schedule_date(fact.get('event_date'), evidence)
                                                   if fact.get('stage') == 'planned' else None),
                            'extracted_date_claim': event_date(fact.get('event_date')),
                        },
                    },
                )
                rows.append({'case': case, 'observation': observation,
                             'created': created_case or created_observation})
    return snapshot, rows, rejected
