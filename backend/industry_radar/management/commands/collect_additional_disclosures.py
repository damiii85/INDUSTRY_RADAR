import json
import os

from django.core.management.base import BaseCommand, CommandError

from industry_radar.disclosure_collection import STRUCTURED_APIS, collect_bundle
from industry_radar.services import DartClient, DartError


class Command(BaseCommand):
    help = '추가 공시 원문 최대 3건과 확인된 정형 API를 검토용 파일로 보존합니다. AI·DB 쓰기 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--corp-code', required=True)
        parser.add_argument('--start', required=True)
        parser.add_argument('--end', required=True)
        parser.add_argument('--receipts', nargs='+', default=[])
        parser.add_argument('--structured', nargs='+', choices=list(STRUCTURED_APIS), default=[])

    def handle(self, *args, **options):
        key = os.getenv('DART_API_KEY', '').strip()
        if not key or key == 'change-me':
            raise CommandError('DART_KEY_NOT_CONFIGURED')
        try:
            result = collect_bundle(DartClient(key), options['corp_code'], options['start'],
                                    options['end'], options['receipts'], options['structured'])
        except DartError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
        if result['errors']:
            raise CommandError('DART_BUNDLE_INCOMPLETE: preserved successful sources; no automatic retry.')
