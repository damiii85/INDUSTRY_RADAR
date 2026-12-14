from django.core.management.base import BaseCommand, CommandError

from industry_radar.models import BusinessReport
from industry_radar.parsing import parse_report
from industry_radar.services import DartError


class Command(BaseCommand):
    help = '저장된 사업보고서의 사업 내용 문단·표와 출처 위치를 저장합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--receipt', required=True)

    def handle(self, *args, **options):
        try:
            blocks, created = parse_report(options['receipt'])
        except BusinessReport.DoesNotExist:
            raise CommandError('먼저 해당 접수번호의 보고서를 수집하세요.') from None
        except DartError as error:
            raise CommandError(str(error)) from None
        ready = sum(block['review_state'] == 'ready' for block in blocks)
        result = 'created' if created else 'unchanged'
        self.stdout.write(
            f'{result}: blocks={len(blocks)} ready={ready} quarantined={len(blocks) - ready}'
        )
