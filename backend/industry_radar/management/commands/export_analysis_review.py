"""Export a readable review sheet; never overwrite existing review notes."""

from html import escape

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from industry_radar.models import CompanySnapshot, SourceBlock


LABELS = {
    'main_business': '주요 사업', 'products_services': '제품·서비스',
    'technologies': '기술', 'new_businesses': '신사업',
    'business_changes': '사업 변화',
}
STAGES = {
    'planned': '계획', 'research': '연구', 'development': '개발',
    'production_supply': '양산·공급', 'revenue_generating': '매출 발생',
    'expanding': '확장', 'withdrawn': '철수', 'unknown': '확인 불가',
}
SUBJECTS = {
    'parent': '본사', 'subsidiary': '자회사', 'consolidated': '연결실체',
    'group': '그룹', 'unknown': '주체 확인 불가',
}


def quoted(text):
    return '\n'.join('> ' + escape(line) for line in text.splitlines())


class Command(BaseCommand):
    help = 'AI 분석과 인용·원문·검토란을 docs/reviews에 내보냅니다. DB는 변경하지 않습니다.'

    def add_arguments(self, parser):
        parser.add_argument('--snapshot', required=True, type=int)

    def handle(self, *args, **options):
        try:
            snapshot = CompanySnapshot.objects.select_related('report__company').get(
                pk=options['snapshot'],
            )
        except CompanySnapshot.DoesNotExist:
            raise CommandError('분석 결과를 찾을 수 없습니다.') from None
        report = snapshot.report
        passages = {p['source_block_id']: p for p in
                    snapshot.validation.get('input', {}).get('passages', [])}
        blocks = {b.pk: b for b in SourceBlock.objects.filter(
            report=report, pk__in=passages,
        )}
        lines = [
            f'# {escape(report.company.name)} {report.fiscal_year} AI 분석 검토', '',
            f'- 분석 ID: {snapshot.pk} / 접수번호: {report.rcept_no}',
            f'- 내보낸 시각: {timezone.localtime():%Y-%m-%d %H:%M:%S %Z}',
            f'- 상태: {snapshot.review_status} / 활성: {snapshot.is_active}',
            f'- 모델: {escape(snapshot.llm_model)} / 프롬프트: {snapshot.prompt_version}',
            f'- [실제 DART 보고서]({report.source_url})', '',
            '이 파일은 검토 메모다. 내용을 수정해도 DB 승인 상태는 바뀌지 않는다.',
            '문단 표본 분석이며 보고서 전체를 검토한 결과가 아니다. '
            'AI에 전달한 조각과 전체 블록을 구분한다. 앞뒤 문맥은 AI가 보지 않았을 수 있다.', '',
            '각 항목의 주체·시점·단계·수치/단위·주장과 인용의 관계를 확인한다. '
            '판정은 미검토 / 통과 / 수정 필요 / 확인 불가 중 하나를 적는다.', '',
        ]
        number = 0
        for field, label in LABELS.items():
            lines.extend([f'## {label}', ''])
            facts = snapshot.facts.get(field, [])
            if not facts:
                lines.extend(['추출 결과 없음. 해당 정보가 회사에 없다는 뜻은 아니다.', ''])
            for fact in facts:
                number += 1
                lines.extend([
                    f'### {number}. {escape(fact["value"])}', '',
                    f'- 단계: {STAGES.get(fact["stage"], fact["stage"])}',
                    f'- 주체: {SUBJECTS.get(fact["subject"], fact["subject"])} '
                    f'/ 명칭: {escape(fact.get("subject_name") or "미지정")}',
                    f'- 사건 시점: {fact.get("event_date") or "확인 불가"}', '',
                    '**판정:** 미검토', '', '**검토 메모:**', '',
                ])
                for proof in fact['evidence']:
                    block_id = proof['source_block_id']
                    block = blocks.get(block_id)
                    lines.extend([f'**근거 블록 {block_id} — AI가 제시한 인용**', '',
                                  quoted(proof['quote']), ''])
                    if block is None:
                        lines.extend(['주의: 해당 보고서에서 근거 블록을 찾지 못함.', ''])
                        continue
                    lines.extend([
                        f'절: {escape(" → ".join(block.section_path))}', '',
                        '**AI에 실제 전달한 원문 조각**', '',
                        quoted(passages[block_id]['text']), '',
                        '<details><summary>전체 블록과 앞뒤 문맥 펼치기</summary>', '',
                        '**전체 근거 블록**', '', quoted(block.text), '',
                        f'XML 줄: {block.source_locator.get("line")} / '
                        f'블록: {block.block_key} / 파서: {block.parser_version}', '',
                    ])
                    neighbors = SourceBlock.objects.filter(
                        report=report, parser_version=block.parser_version,
                        order__in=[block.order - 1, block.order + 1],
                    ).order_by('order')
                    for neighbor in neighbors:
                        position = '앞' if neighbor.order < block.order else '뒤'
                        lines.extend([f'**{position} 블록 {neighbor.pk} '
                                      f'({neighbor.review_state}, AI 제공 여부: '
                                      f'{"제공" if neighbor.pk in passages else "미제공"})**', '',
                                      quoted(neighbor.text), ''])
                    lines.extend(['</details>', '', '---', ''])
        directory = settings.BASE_DIR.parent / 'docs' / 'reviews'
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f'snapshot-{snapshot.pk}.md'
        try:
            with path.open('x', encoding='utf-8') as output:
                output.write('\n'.join(lines))
        except FileExistsError:
            raise CommandError('검토 파일이 이미 있어 메모 보호를 위해 덮어쓰지 않았습니다.') from None
        self.stdout.write(f'exported: docs/reviews/{path.name} facts={number}')
