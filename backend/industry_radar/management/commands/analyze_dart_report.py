from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from industry_radar.ai_client import AIError, GMSClient
from industry_radar.analysis import analyze_report, make_pack, extraction_schema, write_record
from industry_radar.models import BusinessReport


class Command(BaseCommand):
    help = '검증된 원문으로 AI 기업분석·인용 검사·임베딩을 수행합니다(최대 2회 API 호출).'

    def add_arguments(self, parser):
        parser.add_argument('--receipt', required=True)
        parser.add_argument('--prepare', action='store_true',
                            help='AI 호출 없이 실제 전달할 입력과 스키마를 파일로 확인합니다.')

    def handle(self, *args, **options):
        try:
            if options['prepare']:
                report = BusinessReport.objects.select_related('company').get(
                    rcept_no=options['receipt'],
                )
                pack = make_pack(report)
                path = (settings.BASE_DIR.parent / 'data' / 'processed' /
                        'company_analysis' / f'input-{report.rcept_no}.json')
                write_record(path, {'input': pack, 'schema': extraction_schema(pack)})
                self.stdout.write(f'prepared: passages={len(pack["passages"])} '
                                  f'characters={sum(len(p["text"]) for p in pack["passages"])} '
                                  f'file=data/processed/company_analysis/{path.name}')
                return
            snapshot, created = analyze_report(options['receipt'], GMSClient())
        except BusinessReport.DoesNotExist:
            raise CommandError('보고서를 먼저 수집하세요.') from None
        except AIError as error:
            raise CommandError(str(error)) from None
        result = 'created' if created else 'unchanged'
        self.stdout.write(f'{result}: snapshot={snapshot.pk} review={snapshot.review_status} '
                          f'dimensions={snapshot.embedding_dimensions} active={snapshot.is_active}')
