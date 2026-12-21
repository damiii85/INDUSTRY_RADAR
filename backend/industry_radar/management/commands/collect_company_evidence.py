import json

from django.core.management.base import BaseCommand, CommandError

from companies.models import Company
from industry_radar.external_evidence import (
    ExternalDataError, STAT_SCOPES, collect_patents, collect_statistic, save_snapshot,
)


class Command(BaseCommand):
    help = '기업별 특허 후보 최대 3개와 고정된 공식 산업지표를 수집합니다. AI·추천 점수 변경 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--corp-codes', nargs='+', required=True)
        parser.add_argument('--patent-limit', type=int, default=2, choices=[1, 2, 3])
        providers = parser.add_mutually_exclusive_group()
        providers.add_argument('--only-statistics', action='store_true', help='특허를 다시 조회하지 않습니다.')
        providers.add_argument('--only-patents', action='store_true', help='산업 통계를 조회하지 않습니다.')
        parser.add_argument('--statistics-scopes', nargs='+', choices=list(STAT_SCOPES),
                            default=['national_manufacturing', 'robot_parts_software'],
                            help='기업과 관련성을 확인한 산업 통계만 지정합니다.')

    def handle(self, *args, **options):
        codes = options['corp_codes']
        if len(codes) > 3 or len(set(codes)) != len(codes):
            raise CommandError('EXTERNAL_COMPANY_LIMIT')
        companies = list(Company.objects.filter(corp_code__in=codes).order_by('corp_code'))
        if len(companies) != len(codes):
            raise CommandError('EXTERNAL_COMPANY_NOT_FOUND')
        results, errors = [], []
        # Global context queried once, then attached explicitly as reference data.
        statistics = {}
        scopes = [] if options['only_patents'] else list(dict.fromkeys(options['statistics_scopes']))
        for scope in scopes:
            try:
                statistics[scope] = collect_statistic(scope)
            except ExternalDataError as error:
                errors.append({'provider': 'kosis', 'scope': scope, 'code': str(error)})
        for company in companies:
            if options['only_statistics']:
                for scope, data in statistics.items():
                    row, created = save_snapshot(company, 'kosis', scope, data)
                    results.append({'corp_code': company.corp_code, 'provider': 'kosis',
                                    'scope': scope, 'point_count': len(data['points']),
                                    'created': created, 'id': row.pk})
                continue
            try:
                data = collect_patents(company, options['patent_limit'])
                row, created = save_snapshot(company, 'kipris', 'company-name-sample', data)
                results.append({'corp_code': company.corp_code, 'provider': 'kipris',
                                'sample_count': data['sample_count'], 'created': created, 'id': row.pk})
            except ExternalDataError as error:
                errors.append({'provider': 'kipris', 'corp_code': company.corp_code, 'code': str(error)})
            for scope, data in statistics.items():
                try:
                    row, created = save_snapshot(company, 'kosis', scope, data)
                    results.append({'corp_code': company.corp_code, 'provider': 'kosis',
                                    'scope': scope, 'point_count': len(data['points']),
                                    'created': created, 'id': row.pk})
                except ExternalDataError as error:
                    errors.append({'provider': 'kosis', 'scope': scope, 'code': str(error)})
        self.stdout.write(json.dumps({'results': results, 'errors': errors, 'ai_calls': 0},
                                     ensure_ascii=False, indent=2))
        if errors:
            raise CommandError('EXTERNAL_PARTIAL_COLLECTION: successful data preserved; no automatic retry.')
