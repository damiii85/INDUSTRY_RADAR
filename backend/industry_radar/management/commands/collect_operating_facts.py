import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from industry_radar.operating_facts import prepare_facts, save_facts
from industry_radar.services import DartError


class Command(BaseCommand):
    help = '선별 R&D·생산 자료의 지표를 공시 원본 표 셀과 대조합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            payload = json.loads(Path(options['manifest']).read_text(encoding='utf-8'))
            if not isinstance(payload, list) or not 1 <= len(payload) <= 25:
                raise CommandError('OPERATING_INVALID_MANIFEST')
            planned = [row for report in payload for row in prepare_facts(report)]
            created = save_facts(planned) if options['apply'] else 0
        except DartError as error:
            raise CommandError(str(error)) from None
        except (OSError, ValueError, TypeError, ValidationError) as error:
            raise CommandError('OPERATING_INVALID_MANIFEST') from error
        self.stdout.write(json.dumps({'checked': len(planned), 'created': created,
                                      'saved': options['apply']}))
