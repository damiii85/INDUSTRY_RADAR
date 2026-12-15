import json

from django.core.management.base import BaseCommand, CommandError

from industry_radar.ai_client import AIError, GMSClient
from industry_radar.rag_retrieval import approved_corpus, index_approved_windows


class Command(BaseCommand):
    help = '승인 사례의 발췌 검색용 색인 계획. --apply 시 임베딩·DocumentChunk 저장(최대 50개), 승인 상태 변경 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            if not options['apply']:
                self.stdout.write(json.dumps({'planned_passages': len(approved_corpus()),
                                             'embedding_calls': 0, 'saved': False}))
                return
            self.stdout.write(json.dumps(index_approved_windows(GMSClient()), ensure_ascii=False))
        except AIError as error:
            raise CommandError(str(error)) from None
