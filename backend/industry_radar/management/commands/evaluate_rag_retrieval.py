"""Offline retrieval only: gold labels never enter embedding or ranking input."""
import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from industry_radar.ai_client import AIError, GMSClient
from industry_radar.models import BusinessCase
from industry_radar.rag_retrieval import compare_rankings, indexed_vectors
from industry_radar.rag_services import retrieve


class Command(BaseCommand):
    help = '고정 질문의 검색 순위 비교. --apply에서만 쿼리 임베딩 호출; 답변 생성·운영 검색 변경 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        root = Path(settings.BASE_DIR).parent
        fixture = root / 'docs/validation/rag_retrieval_questions.json'
        questions = json.loads(fixture.read_text(encoding='utf-8'))
        if not options['apply']:
            self.stdout.write(json.dumps({'questions': len(questions), 'embedding_calls': 0}))
            return
        client = GMSClient()
        folder = root / 'data/processed/rag-retrieval-evaluation'
        folder.mkdir(parents=True, exist_ok=True)
        results, calls = [], 0
        try:
            for item in questions:
                case = BusinessCase.objects.get(company__corp_code='00106623', case_key=item['case_key'])
                params = {'case_id': case.pk, 'company_id': case.company_id,
                          'years': list(range(2021, 2026)), 'as_of': timezone.localdate(),
                          'question': item['question']}
                passages = retrieve(params, include_unmatched=True)
                vectors = indexed_vectors(passages, client.embedding_model)
                key = hashlib.sha256(json.dumps([client.base, client.embedding_model,
                                               item['question']], ensure_ascii=False).encode()).hexdigest()
                cache = folder / (key + '.json')
                if cache.exists():
                    vector = json.loads(cache.read_text())
                else:
                    vector, _ = client.embed(item['question'])
                    cache.write_text(json.dumps(vector))
                    calls += 1
                rankings = compare_rankings(passages, vector, vectors)
                row = {'id': item['id'], 'split': item['split'], 'question': item['question'],
                       'gold_receipt': item['gold_receipt'], 'rankings': {}}
                for name, ranking in rankings.items():
                    receipts = [p['proof']['rcept_no'] for p in ranking]
                    rank = receipts.index(item['gold_receipt']) + 1 if item['gold_receipt'] in receipts else None
                    row['rankings'][name] = {'receipts': receipts, 'gold_rank': rank}
                results.append(row)
        except AIError as error:
            raise CommandError(str(error)) from None
        metrics = {}
        for split in ('development', 'holdout'):
            subset = [r for r in results if r['split'] == split]
            metrics[split] = {}
            for name in ('lexical', 'semantic', 'hybrid_rrf'):
                ranks = [r['rankings'][name]['gold_rank'] for r in subset]
                metrics[split][name] = {
                    'n': len(ranks), 'hit_at_1': sum(r == 1 for r in ranks) / len(ranks),
                    'mrr': sum(1 / r if r else 0 for r in ranks) / len(ranks),
                    'recall_at_2': sum(bool(r and r <= 2) for r in ranks) / len(ranks)}
        unknowns = [r for r in results if r['split'] == 'unanswerable']
        report = {'fixture_sha256': hashlib.sha256(fixture.read_bytes()).hexdigest(),
                  'evaluated_at': timezone.now().isoformat(), 'model': client.embedding_model,
                  'embedding_calls': calls, 'metrics': metrics,
                  'unanswerable_with_candidates': {name: sum(bool(r['rankings'][name]['receipts'])
                      for r in unknowns) for name in ('lexical', 'semantic', 'hybrid_rrf')},
                  'results': results, 'production_strategy_changed': False}
        (folder / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        self.stdout.write(json.dumps({k: v for k, v in report.items() if k != 'results'}, ensure_ascii=False))
