"""Apply an explicitly source-reviewed revenue manifest; no extraction or AI calls."""
import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from industry_radar.models import BusinessReport, RevenueSegment, RevenueStructure, SourceBlock
from industry_radar.parsing import PARSER_VERSION, extract_blocks
from industry_radar.revenue import valid_structure
from industry_radar.revenue_import import StructureInput, import_structure


def prepare(manifest):
    if manifest.get('version') != 'reviewed-historical-revenue-v1' or not 1 <= len(manifest['rows']) <= 8:
        raise ValueError('INVALID_SCOPE')
    prepared = []
    for item in manifest['rows']:
        if not item.get('review_notes'):
            raise ValueError('REVIEW_NOTES_REQUIRED')
        report = BusinessReport.objects.get(rcept_no=item['payload']['rcept_no'], is_current=True,
                                           is_withdrawn=False, filed_at__date__lte=timezone.localdate())
        if report.active_parser_version not in (None, '', PARSER_VERSION):
            raise ValueError('OTHER_PARSER_ACTIVE')
        root = (settings.BASE_DIR.parent / 'data/raw').resolve()
        path = (root / report.raw_path).resolve()
        if not path.is_relative_to(root):
            raise ValueError('UNSAFE_SOURCE_PATH')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != report.raw_sha256:
            raise ValueError('RAW_HASH_MISMATCH')
        original = {block['block_key']: block for block in extract_blocks(raw)}
        proofs = []
        for proof in item['proofs']:
            block = SourceBlock.objects.get(report=report, parser_version=PARSER_VERSION,
                block_key=proof['block_key'], text_sha256=proof['text_sha256'], review_state='ready')
            source = original.get(block.block_key)
            if (not source or source['text'] != block.text or source['review_state'] != 'ready'
                    or hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256
                    or not proof['quote'].strip() or proof['quote'] not in block.text):
                raise ValueError('SOURCE_MISMATCH')
            proofs.append({'source_block_id': block.pk, 'quote': proof['quote']})
        payload = json.loads(json.dumps(item['payload']))
        for segment in payload['segments']:
            segment['evidence'] = proofs
        validator = StructureInput(data=payload)
        validator.is_valid(raise_exception=True)
        prepared.append((report, payload))
    return prepared


class Command(BaseCommand):
    help = '검토 완료된 과거 매출 manifest의 원문 ZIP·인용을 대조합니다. --apply만 선별 승인 저장.'

    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        from django.core.exceptions import ObjectDoesNotExist
        from rest_framework.exceptions import ValidationError
        try:
            path = Path(options['manifest'])
            if path.stat().st_size > 1024 * 1024:
                raise ValueError('MANIFEST_TOO_LARGE')
            manifest = json.loads(path.read_text(encoding='utf-8'))
            prepared = prepare(manifest)
            if not options['apply']:
                self.stdout.write(json.dumps({'checked': len(prepared), 'saved': False, 'ai_calls': 0}))
                return
            directory = settings.BASE_DIR.parent / 'data/processed/historical-revenue'
            directory.mkdir(parents=True, exist_ok=True)
            report_ids = [report.pk for report, _ in prepared]
            existing = list(RevenueStructure.objects.filter(report_id__in=report_ids))
            backup = [*existing, *RevenueSegment.objects.filter(structure__in=existing)]
            stamp = timezone.now().strftime('%Y%m%dT%H%M%S%f')
            (directory / f'before-{stamp}.json').write_text(serializers.serialize('json', backup), encoding='utf-8')
            results = []
            with transaction.atomic():
                list(BusinessReport.objects.select_for_update().filter(pk__in=report_ids).order_by('pk'))
                for report, payload in prepare(manifest):
                    structure, created = import_structure(payload)
                    if not valid_structure(structure):
                        raise ValueError('INVALID_STRUCTURE')
                    if structure.review_status != 'approved':
                        if structure.review_status != 'review_required':
                            raise ValueError('EXISTING_REVIEW_CONFLICT')
                        structure.review_status = 'approved'
                        structure.reviewed_at = timezone.now()
                        structure.save(update_fields=['review_status', 'reviewed_at'])
                    results.append({'id': structure.pk, 'receipt': report.rcept_no, 'created': created})
            audit = {'manifest_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                     'review_method': 'assistant_source_review_requested_by_user',
                     'results': results, 'ai_calls': 0, 'not_independent_human_review': True}
            (directory / f'applied-{stamp}.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
            self.stdout.write(json.dumps(audit, ensure_ascii=False))
        except (OSError, ValueError, KeyError, TypeError, ObjectDoesNotExist, ValidationError) as error:
            raise CommandError(f'HISTORICAL_REVENUE_REVIEW_FAILED: {type(error).__name__}') from None
