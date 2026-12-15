"""Versioned approved-window index and offline retrieval comparison.

The production question endpoint keeps lexical retrieval until evaluation
justifies a switch. These are document vectors, never company feature vectors.
"""

import hashlib
from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from benchmark.recommendations import cosine
from benchmark.services import hashed
from .ai_client import AIError
from .models import BusinessCase, BusinessReport, DocumentChunk
from .rag_services import retrieve


CHUNKING_VERSION = 'approved-case-window-v1'


def passage_key(passage):
    return hashed({'block': passage['source_block_id'], 'offset': passage['offset'],
                   'text': passage['text']})


def approved_corpus():
    passages = {}
    for case in BusinessCase.objects.filter(review_status='approved', is_active=True).order_by('pk'):
        params = {'case_id': case.pk, 'company_id': case.company_id, 'years': list(range(2021, 2026)),
                  'as_of': timezone.localdate(), 'question': ''}
        for passage in retrieve(params, include_unmatched=True):
            key = passage_key(passage)
            if key not in passages:
                passages[key] = {**passage, 'case_ids': []}
            passages[key]['case_ids'].append(case.pk)
    return passages


def index_approved_windows(client):
    corpus = approved_corpus()
    if len(corpus) > 50:
        raise AIError('RAG_INDEX_SAMPLE_LIMIT')
    signature = hashed(corpus)
    groups = defaultdict(list)
    calls = 0
    for key, passage in sorted(corpus.items()):
        text_hash = hashlib.sha256(passage['text'].encode()).hexdigest()
        report = BusinessReport.objects.get(rcept_no=passage['proof']['rcept_no'])
        cached = DocumentChunk.objects.filter(
            report=report, chunking_version=CHUNKING_VERSION,
            input_sha256=text_hash, embedding_model=client.embedding_model,
            embedding_dimensions=1536, text=passage['text'],
        ).exclude(embedding=None).first()
        if cached:
            vector = list(cached.embedding)
            cosine(vector, vector)
        else:
            vector, _ = client.embed(passage['text'])
            cosine(vector, vector)
            calls += 1
        groups[report.pk].append({'key': key, 'passage': passage, 'text_hash': text_hash,
                                  'vector': vector, 'parser': report.active_parser_version})
    with transaction.atomic():
        # Lock reports before activating an index; never change review statuses.
        list(BusinessReport.objects.select_for_update().filter(pk__in=sorted(groups)).order_by('pk'))
        if hashed(approved_corpus()) != signature:
            raise AIError('RAG_INDEX_SOURCE_CHANGED')
        created = 0
        for report_id, rows in groups.items():
            if DocumentChunk.objects.filter(report_id=report_id, is_active=True).exclude(
                    chunking_version=CHUNKING_VERSION).exists():
                raise AIError('RAG_OTHER_INDEX_ACTIVE')
            processing_key = hashed({'purpose': CHUNKING_VERSION, 'model': client.embedding_model,
                                     'rows': [(r['key'], r['passage']['case_ids'], r['parser']) for r in rows]})
            DocumentChunk.objects.filter(report_id=report_id, chunking_version=CHUNKING_VERSION,
                                         is_active=True).exclude(processing_key=processing_key).update(is_active=False)
            for position, row in enumerate(rows):
                passage = row['passage']
                chunk, was_created = DocumentChunk.objects.get_or_create(
                    report_id=report_id, processing_key=processing_key, chunk_index=position, defaults={
                        'parser_version': row['parser'], 'chunking_version': CHUNKING_VERSION,
                        'text': passage['text'], 'input_sha256': row['text_hash'],
                        'source_spans': [{'source_block_id': passage['source_block_id'],
                            'start': passage['offset'], 'end': passage['offset'] + len(passage['text']),
                            'case_ids': passage['case_ids'], 'passage_key': row['key']}],
                        'section_path': passage['proof']['section_path'], 'embedding': row['vector'],
                        'embedding_model': client.embedding_model, 'embedding_dimensions': 1536,
                        'is_active': True,
                    })
                if chunk.text != passage['text'] or chunk.input_sha256 != row['text_hash']:
                    raise AIError('RAG_INDEX_VERSION_CONTENT_CHANGED')
                if not chunk.is_active:
                    chunk.is_active = True
                    chunk.save(update_fields=['is_active'])
                created += int(was_created)
    return {'passages': len(corpus), 'created': created, 'embedding_calls': calls,
            'chunking_version': CHUNKING_VERSION, 'embedding_model': client.embedding_model,
            'production_strategy_changed': False}


def indexed_vectors(passages, model):
    """Only matching, intact windows in the caller's already validated scope."""
    vectors = {}
    hashes = {hashlib.sha256(p['text'].encode()).hexdigest() for p in passages}
    for chunk in DocumentChunk.objects.filter(
            is_active=True, chunking_version=CHUNKING_VERSION, embedding_model=model,
            embedding_dimensions=1536, input_sha256__in=hashes).select_related('report'):
        if hashlib.sha256(chunk.text.encode()).hexdigest() != chunk.input_sha256:
            raise AIError('RAG_INDEX_HASH_MISMATCH')
        for passage in passages:
            key = passage_key(passage)
            if (chunk.text == passage['text'] and chunk.report.rcept_no == passage['proof']['rcept_no']
                    and any(span.get('passage_key') == key for span in chunk.source_spans)):
                vectors[key] = list(chunk.embedding)
    if len(vectors) != len({passage_key(p) for p in passages}):
        raise AIError('RAG_INDEX_INCOMPLETE_OR_MODEL_MISMATCH')
    return vectors


def compare_rankings(passages, query_vector, vectors):
    lexical = sorted((p for p in passages if p['score'] > 0),
                     key=lambda p: (-p['score'], p['source_block_id']))
    semantic_scores = {passage_key(p): cosine(query_vector, vectors[passage_key(p)]) for p in passages}
    semantic = sorted(passages, key=lambda p: (-semantic_scores[passage_key(p)], p['source_block_id']))
    scores = defaultdict(float)
    for ranking in (lexical, semantic):
        for rank, passage in enumerate(ranking, 1):
            scores[passage_key(passage)] += 1 / (60 + rank)
    hybrid = sorted(passages, key=lambda p: (-scores[passage_key(p)], -semantic_scores[passage_key(p)], p['source_block_id']))
    return {'lexical': lexical, 'semantic': semantic, 'hybrid_rrf': hybrid}
