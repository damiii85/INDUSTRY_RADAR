import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from industry_radar.revenue_import import import_structure


class Command(BaseCommand):
    help = '근거 문단을 지정한 매출 구조 JSON을 검토 대기 상태로 저장합니다. 자동 승인·AI 호출 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--file', required=True)

    def handle(self, *args, **options):
        try:
            path = Path(options['file'])
            if path.stat().st_size > 1024 * 1024:
                raise CommandError('REVENUE_INPUT_TOO_LARGE')
            payload = json.loads(path.read_text(encoding='utf-8'))
            structure, created = import_structure(payload)
        except (OSError, UnicodeError, ValueError):
            raise CommandError('REVENUE_INVALID_INPUT_FILE') from None
        except ValidationError:
            raise CommandError('REVENUE_VALIDATION_FAILED: check periods, basis, exact quotes and existing drafts.') from None
        self.stdout.write(f'{"created" if created else "unchanged"}: revenue_structure={structure.pk} '
                          f'review_status={structure.review_status}')
