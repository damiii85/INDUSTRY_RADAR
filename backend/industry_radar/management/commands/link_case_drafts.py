import json

from django.core.management.base import BaseCommand, CommandError

from industry_radar.case_review import CaseReviewError, link_draft_cases, review_plan


class Command(BaseCommand):
    help = '같은 사건으로 검토한 비활성 사례의 관측을 연결합니다. 기본은 계획 조회, 승인·삭제 없음.'

    def add_arguments(self, parser):
        parser.add_argument('--source', type=int, required=True)
        parser.add_argument('--target', type=int, required=True)
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--expected-hash')
        parser.add_argument('--reason')

    def handle(self, *args, **options):
        try:
            if options['apply']:
                plan = link_draft_cases(options['source'], options['target'],
                                        options['expected_hash'], options['reason'])
            else:
                plan = review_plan(options['source'], options['target'])
        except CaseReviewError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(json.dumps({'applied': options['apply'], **plan},
                                     ensure_ascii=False, indent=2))
