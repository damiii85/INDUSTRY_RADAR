from html import escape

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from industry_radar.case_drafts import prepare_case_drafts
from industry_radar.models import CompanySnapshot


class Command(BaseCommand):
    help = 'AI 결과의 신사업·사업 변화에서 비활성 검토 초안만 만들고 검토 문서를 내보냅니다.'

    def add_arguments(self, parser):
        parser.add_argument('--snapshot', required=True, type=int)

    def handle(self, *args, **options):
        try:
            snapshot, rows, rejected = prepare_case_drafts(options['snapshot'])
        except CompanySnapshot.DoesNotExist:
            raise CommandError('해당 공시 분석이 없습니다.') from None
        lines = [f'# 사례 초안 검토 — {escape(snapshot.report.company.name)}', '',
                 f'분석 {snapshot.pk} / 보고서 {snapshot.report.rcept_no}', '',
                 'AI 초안이다. 주체·시점·단계·신규성을 직접 검토해야 한다. '
                 '이 문서를 수정해도 DB는 승인되지 않으며, 초안은 추천에서 제외한다.', '']
        for row in rows:
            case, observation = row['case'], row['observation']
            lines.extend([f'## 사례 {case.pk}: {escape(case.title)}', '',
                          f'- 상태: {case.review_status}, 활성: {case.is_active}',
                          f'- 주체: {escape(str(case.subject))}',
                          f'- 단계: {observation.stage}',
                          f'- 사건 시점: {escape(str(observation.event_date))}',
                          f'- 계획 일정(실행 확인 아님): {escape(str(observation.validation.get("planned_event_date")))}',
                          f'- 관찰 사업연도: {observation.report.fiscal_year}', '',
                          '**판정:** 미검토', '', '**메모:**', ''])
            for proof in observation.evidence:
                lines.extend([f'근거 블록: {proof["source_block_id"]}', '',
                              '> ' + escape(proof['quote']).replace('\n', '\n> '), ''])
            lines.extend([f'[공시 원문]({observation.report.source_url})', ''])
        path = settings.BASE_DIR.parent / 'docs' / 'reviews' / f'case-drafts-{snapshot.pk}.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open('x', encoding='utf-8') as output:
                output.write('\n'.join(lines))
        except FileExistsError:
            self.stdout.write('기존 검토 메모는 보존했습니다.')
        self.stdout.write(f'drafts={len(rows)} created={sum(row["created"] for row in rows)} '
                          f'rejected={rejected} review=docs/reviews/{path.name}')
