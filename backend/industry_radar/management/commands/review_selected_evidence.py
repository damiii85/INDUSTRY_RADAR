import json
from pathlib import Path
from decimal import InvalidOperation

from django.core.exceptions import ObjectDoesNotExist
from django.core.management.base import BaseCommand, CommandError

from industry_radar.ai_client import AIError, GMSClient
from industry_radar.selected_evidence import apply_selection, prepare_selection
from industry_radar.services import DartError


class Command(BaseCommand):
    help = '검토 완료 선별 manifest의 출처를 대조합니다. --apply는 임베딩·선별 승인 저장.'

    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            manifest = json.loads(Path(options['manifest']).read_text(encoding='utf-8'))
            prepared = prepare_selection(manifest)
            if options['apply']:
                result = apply_selection(manifest, prepared, GMSClient())
            else:
                result = dict(snapshots=len(prepared['snapshots']),
                              cases=len(prepared['cases']),
                              revenues=len(prepared['revenues']),
                              checked_blocks=len(prepared['checked_blocks']),
                              embedding_calls=0, saved=False)
        except (DartError, AIError) as error:
            raise CommandError(str(error)) from None
        except ObjectDoesNotExist:
            raise CommandError('SELECTION_SOURCE_NOT_FOUND') from None
        except (OSError, ValueError, KeyError, TypeError, InvalidOperation):
            raise CommandError('SELECTION_INVALID_MANIFEST_OR_CACHE') from None
        self.stdout.write(json.dumps(result, ensure_ascii=False))
