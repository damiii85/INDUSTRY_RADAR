"""Bounded offline generation evaluation; never changes publication approvals."""
import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from industry_radar.ai_client import AIError, GMSClient
from industry_radar.models import SourceBlock
from industry_radar.parsing import PARSER_VERSION, extract_blocks
from industry_radar.rag_services import SYSTEM, schema, validate_answer


class Command(BaseCommand):
    help = '공개 원문 고정 16문항의 오프라인 답변 검사. --apply에서만 GMS 호출, 승인·회원 기록 변경 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--ids', help='일부 개발 문항만 재검사: 예 L2,L5,W2. 전체 평가와 별도 저장.')

    def handle(self, *args, **options):
        root = Path(settings.BASE_DIR).parent
        fixture_path = root / 'docs/validation/rag_answer_questions.json'
        fixture = json.loads(fixture_path.read_text(encoding='utf-8'))
        questions = fixture['questions']
        selected = set(options['ids'].split(',')) if options['ids'] else None
        if selected:
            if selected - {item['id'] for item in questions}:
                raise CommandError('RAG_EVALUATION_UNKNOWN_QUESTION_ID')
            questions = [item for item in questions if item['id'] in selected]
        if not options['apply']:
            self.stdout.write(json.dumps({'questions': len(questions), 'external_calls': 0,
                                         'approval_changes': 0}))
            return
        if len(questions) > 20:
            raise CommandError('RAG_EVALUATION_QUESTION_LIMIT')
        client = GMSClient()
        folder = root / 'data/processed/rag-answer-evaluation'
        folder.mkdir(parents=True, exist_ok=True)
        sources, archives, results, calls = {}, {}, [], 0
        try:
            for key, definition in fixture['sources'].items():
                block = SourceBlock.objects.select_related('report__company').get(
                    report__rcept_no=definition['receipt'], text__contains=definition['anchor'],
                    review_state='ready', kind='paragraph', parser_version=PARSER_VERSION)
                report = block.report
                if report.pk not in archives:
                    raw = (root / 'data/raw' / report.raw_path).read_bytes()
                    if hashlib.sha256(raw).hexdigest() != report.raw_sha256:
                        raise AIError('RAG_EVAL_ARCHIVE_HASH_MISMATCH')
                    archives[report.pk] = {row['block_key']: row['text'] for row in extract_blocks(raw)}
                if (hashlib.sha256(block.text.encode()).hexdigest() != block.text_sha256
                        or archives[report.pk].get(block.block_key) != block.text or len(block.text) > 4000):
                    raise AIError('RAG_EVAL_SOURCE_INVALID')
                sources[key] = {'source_block_id': block.pk, 'text': block.text, 'offset': 0,
                    'company_name': report.company.name, 'proof': {
                        'source_block_id': block.pk, 'rcept_no': report.rcept_no,
                        'fiscal_year': report.fiscal_year, 'source_url': report.source_url,
                        'section_path': block.section_path,
                        'excerpt': {'leading_omitted': False, 'trailing_omitted': False}}}
            for item in questions:
                passages = [sources[key] for key in item['sources']]
                # Explicit provenance metadata prevents a mixed-corpus fixture from
                # testing whether the model can guess the owner of an anonymous paragraph.
                pack = {'question': item['question'], 'scope': {'as_of': timezone.localdate().isoformat()},
                        'passages': [{
                    'source_block_id': p['source_block_id'], 'text': p['text'],
                    'company_name': p['company_name'], 'rcept_no': p['proof']['rcept_no'],
                    'fiscal_year': p['proof']['fiscal_year']} for p in passages]}
                messages = [{'role': 'system', 'content': SYSTEM},
                            {'role': 'user', 'content': json.dumps(pack, ensure_ascii=False)}]
                signature = json.dumps([messages, client.base, client.model, schema(passages)],
                                       ensure_ascii=False, sort_keys=True)
                cache = folder / (hashlib.sha256(signature.encode()).hexdigest() + '.json')
                if cache.exists():
                    record = json.loads(cache.read_text(encoding='utf-8'))
                else:
                    output, event = client.extract(messages, schema(passages))
                    record = {'output': output, 'event': event}
                    cache.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
                    calls += 1
                output = record['output']
                try:
                    statements, citations = validate_answer(output, passages)
                    valid, error = True, None
                except AIError as exc:
                    statements, citations, valid, error = [], [], False, str(exc)
                results.append({**item, 'output': output, 'answer': '\n\n'.join(statements),
                                'citation_count': len(citations), 'citation_valid': valid,
                                'error': error, 'answerability_match': valid and
                                output['answerable'] == item['expected_answerable']})
                (folder / 'progress.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        except AIError as error:
            raise CommandError(str(error)) from None
        report = {'fixture_sha256': hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
                  'evaluated_at': timezone.now().isoformat(), 'model': client.model,
                  'external_calls': calls, 'approval_changes': 0, 'n': len(results),
                  'citation_valid': sum(row['citation_valid'] for row in results),
                  'answerability_match': sum(row['answerability_match'] for row in results),
                  'semantic_support_review': 'manual_required_not_proven_by_literal_match',
                  'scope': fixture['scope'], 'results': results}
        filename = 'results-selected.json' if selected else 'results.json'
        report['selected_ids'] = sorted(selected) if selected else None
        (folder / filename).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        self.stdout.write(json.dumps({k: v for k, v in report.items() if k != 'results'}, ensure_ascii=False))
