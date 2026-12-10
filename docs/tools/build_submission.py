"""Build review DOCX/XLSX and diagrams from approved design sources.

Documentation-only tools: PyYAML, python-docx, openpyxl, Pillow.
Never reads .env, calls providers, or changes application code/database.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import html
import json
from pathlib import Path
import re

import yaml
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.properties import CalcProperties
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / 'docs'
OUT = ROOT / 'outputs' / '작성본'
DESIGN = DOCS / 'design'


def load_tasks():
    with (DOCS / 'WBS.csv').open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


class Drawing:
    def __init__(self, width, height):
        self.image = Image.new('RGB', (width, height), 'white')
        self.pen = ImageDraw.Draw(self.image)
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/>']
        self.font = Path('C:/Windows/Fonts/malgun.ttf')
        if not self.font.exists():
            raise RuntimeError('Korean font required: adjust Drawing.font for this PC')

    def rect(self, box, fill='#ffffff', outline='#254766'):
        x, y, right, bottom = box
        self.pen.rectangle(box, fill=fill, outline=outline, width=2)
        self.parts.append(f'<rect x="{x}" y="{y}" width="{right-x}" height="{bottom-y}" fill="{fill}" stroke="{outline}" stroke-width="2"/>')

    def line(self, points, color='#61788c', width=2):
        self.pen.line(points, fill=color, width=width)
        pts = ' '.join(f'{x},{y}' for x, y in points)
        self.parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}"/>')

    def ellipse(self, box, fill='#f1f6fd'):
        self.pen.ellipse(box, fill=fill, outline='#254766', width=2)
        x, y, r, b = box
        self.parts.append(f'<ellipse cx="{(x+r)/2}" cy="{(y+b)/2}" rx="{(r-x)/2}" ry="{(b-y)/2}" fill="{fill}" stroke="#254766" stroke-width="2"/>')

    def text(self, x, y, value, size=22, fill='#172c42'):
        font = ImageFont.truetype(str(self.font), size)
        self.pen.text((x, y), value, font=font, fill=fill)
        self.parts.append(f'<text x="{x}" y="{y+size}" font-family="Malgun Gothic,Noto Sans KR,sans-serif" font-size="{size}" fill="{fill}">{html.escape(value)}</text>')

    def save(self, name):
        (DESIGN / (name + '.svg')).write_text(''.join(self.parts) + '</svg>\n', encoding='utf-8')
        self.image.save(DESIGN / (name + '.png'))


def diagrams():
    use = Drawing(1500, 1180)
    use.text(35, 15, 'INDUSTRY RADAR v2 · Use Case · 설계/미구현', 28)
    use.rect((340, 80, 1160, 1110))
    use.text(370, 95, '시스템 경계', 24)
    actors = [(150, 220, '비로그인 사용자'), (150, 735, '로그인 사용자'), (1340, 850, '관리자')]
    for x, y, label in actors:
        use.ellipse((x-22, y-22, x+22, y+22), '#ffffff')
        use.line([(x, y+22), (x, y+90)])
        use.line([(x-45, y+48), (x+45, y+48)])
        use.line([(x, y+90), (x-35, y+130)])
        use.line([(x, y+90), (x+35, y+130)])
        use.text(x-85, y+142, label, 23)
    cases = [
        ('기업 검색·상세', 450, 170), ('타임라인·공시 근거', 450, 280),
        ('가입·로그인', 450, 390), ('커뮤니티 읽기', 450, 500),
        ('과거 유사 기업·AI 후보', 450, 640), ('범위 지정 RAG', 450, 750),
        ('본인 글·댓글 CRUD', 450, 860), ('로그아웃', 450, 970),
        ('수집·구조화·검수·공개', 820, 710), ('게시물 숨김', 820, 880),
    ]
    for index, (label, x, y) in enumerate(cases):
        source = (195, 268) if index < 4 else (195, 783) if index < 8 else (1295, 898)
        target = (x, y+35) if index < 8 else (x+300, y+35)
        use.line([source, target])
    # Actor generalization: Member inherits public Guest uses.
    use.line([(100, 720), (25, 680), (25, 325), (125, 325)])
    use.line([(125, 325), (105, 313), (105, 337), (125, 325)])
    use.text(30, 570, '일반화', 20)
    for label, x, y in cases:
        use.ellipse((x, y, x+300, y+70))
        use.text(x+18, y+20, label, 21)
    use.text(360, 1130, '회원 기능: 로그인 선행 · 작성자 서버 검증 · 관리자 운영은 별도 권한', 20)
    use.save('use-case')

    dbml = (DOCS / 'ERD.dbml').read_text(encoding='utf-8')
    tables = {}
    for match in re.finditer(r'^Table (\w+) \{\n(.*?)^\}', dbml, re.M | re.S):
        name, body = match.groups()
        if name not in {'auth_user', 'django_session'} and not name.startswith(('companies_', 'industry_radar_')):
            continue
        fields = []
        for line in body.splitlines():
            fm = re.match(r'^  (\w+|"order") ([\w()]+)(?: \[(.*?)\])?$', line)
            if fm:
                col, typ, flags = fm.groups()
                markers = (' PK' if flags and 'pk' in flags else '') + (' UQ' if flags and 'unique' in flags else '')
                fields.append(f'{col}: {typ}{markers}')
        tables[name] = fields
    positions, col_y = {}, [100, 100, 100]
    for index, (name, fields) in enumerate(tables.items()):
        col = min(range(3), key=lambda i: col_y[i])
        x, y = 30 + col * 690, col_y[col]
        height = 60 + len(fields) * 29
        positions[name] = (x, y, x+650, y+height)
        col_y[col] += height + 100
    erd = Drawing(2100, max(col_y)+80)
    erd.text(30, 20, 'INDUSTRY RADAR v2 · 9개 도메인 + 기본 User/세션 · ERD.dbml 원본 참조', 27)
    relations = re.findall(r'^Ref: (\w+)\.(\w+) > (\w+)\.(\w+)', dbml, re.M)
    for child, field, parent, _ in relations:
        if child not in positions or parent not in positions or child == parent:
            continue
        a, b = positions[child], positions[parent]
        source, target = ((a[0]+a[2])//2, a[1]), ((b[0]+b[2])//2, b[3])
        erd.line([source, (source[0], source[1]-28), (target[0], source[1]-28), target], '#a6b9cb')
        erd.text(source[0]+5, source[1]-28, 'N', 18)
        erd.text(target[0]+5, target[1], '1', 18)
    for name, fields in tables.items():
        x, y, right, bottom = positions[name]
        erd.rect((x, y, right, bottom))
        erd.rect((x, y, right, y+43), '#214f77')
        erd.text(x+12, y+7, name, 22, '#ffffff')
        for index, field in enumerate(fields):
            erd.text(x+12, y+50+index*29, field, 21)
    erd.text(30, max(col_y), '선: FK N→1 · nullable/인덱스/부분 UNIQUE/서비스 제약은 DBML·ERD.md 참조 · 모델 미구현', 22)
    erd.save('ERD-v2')

    wire = Drawing(1500, 1100)
    wire.text(30, 15, 'INDUSTRY RADAR v2 · 와이어프레임 · 실제 서비스 화면 아님', 27)
    blocks = [
        (30, 80, '검색 /', ['로고 · 탐색 · 커뮤니티 · 로그인', '서비스 설명', '[기업명/코드 입력] [검색]', '기업 카드 · 분석 지원 상태', '검색 결과 없음 / 오류 / skeleton', '페이지네이션 · URL q/page']),
        (780, 80, '기업 /companies/:id', ['기업명 · 정보 · 준비 상태', '연도 · 기준일   [AI 신사업 분석]', '과거 기업 | 변화 | 후보', '요약 · 한계 → 사례 → 근거', '원문 drawer · 공시 링크', 'RAG 범위 → 질문 → 답변/출처']),
        (30, 590, '커뮤니티 /insights', ['검색 · 기업 조건 · [작성]', '글 목록 · 기업 링크 · 페이지', '상세 본문 · 작성자 · 수정/삭제', '댓글 목록 · 작성 · 본인 변경', '빈 결과 / 권한 / 삭제 안내']),
        (780, 590, '인증·작성 폼', ['로그인/가입: 필드 · 즉시 오류', '게시글: 기업 선택 · 제목 · 본문', '기존 입력 보존 · [저장] · 취소', '처리 중 중복 제출 방지', '키보드 · 가시 포커스 · 반응형']),
    ]
    for x, y, title, lines in blocks:
        wire.rect((x, y, x+690, y+455))
        wire.rect((x, y, x+690, y+52), '#214f77')
        wire.text(x+18, y+12, title, 26, '#ffffff')
        for i, line in enumerate(lines):
            wire.text(x+25, y+83+i*49, line, 25)
    wire.save('wireframes-v2')


def markdown(doc, filename):
    text = (DOCS / filename).read_text(encoding='utf-8')
    lines = text.splitlines()
    i, code = 0, False
    while i < len(lines):
        line = lines[i]
        if line.startswith('```'):
            code = not code
            i += 1
            continue
        if line.startswith('|') and not code:
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                cells = [c.strip().replace('`', '') for c in lines[i].strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', c or ' ') for c in cells):
                    rows.append(cells)
                i += 1
            table(doc, rows)
            continue
        if line.strip():
            value = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', line)
            value = value.replace('**', '').replace('`', '')
            if value.startswith('#'):
                level = min(len(value)-len(value.lstrip('#'))+1, 3)
                doc.add_heading(value.lstrip('#').strip(), level=level)
            else:
                p = doc.add_paragraph(value)
                if code:
                    for run in p.runs:
                        run.font.size = Pt(8)
        i += 1


def table(doc, rows):
    if not rows:
        return
    columns = max(map(len, rows))
    result = doc.add_table(rows=0, cols=columns)
    try:
        result.style = 'Table Grid'
    except KeyError:
        pass
    for index, values in enumerate(rows):
        row = result.add_row()
        for j, value in enumerate(values):
            row.cells[j].text = str(value)
            for p in row.cells[j].paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8 if columns > 5 else 9)
        if index == 0:
            prop = row._tr.get_or_add_trPr()
            prop.append(OxmlElement('w:tblHeader'))
        # Keep row cells together when possible; no fixed heights.
    doc.add_paragraph()


def shape(schema, all_schemas, depth=0):
    if '$ref' in schema:
        name = schema['$ref'].split('/')[-1]
        return name if depth > 2 else shape(all_schemas[name], all_schemas, depth+1)
    if schema.get('type') == 'array':
        return [shape(schema['items'], all_schemas, depth+1)]
    if schema.get('type') == 'object':
        return {k+('?' if k not in schema.get('required', []) else ''): shape(v, all_schemas, depth+1) for k, v in schema.get('properties', {}).items()}
    return schema.get('enum', schema.get('type', 'object'))


def word(template):
    doc = Document(template)
    # The supplied template omits some standard English-named styles.
    # Keep its styles and supplement missing ones instead of replacing the package.
    baseline = Document()
    for name in ['Title', 'Normal', 'Heading 1', 'Heading 2', 'Heading 3', 'Table Grid']:
        if name not in doc.styles:
            doc.styles._element.append(copy.deepcopy(baseline.styles[name]._element))
    body = doc._element.body
    for item in list(body):
        if item.tag != qn('w:sectPr'):
            body.remove(item)
    # Remove the old sample illustrations' unused main-document relationships.
    # Template styles/section/header/footer remain; only our three figures are added.
    for relationship in list(doc.part.rels.values()):
        if relationship.reltype.endswith('/image'):
            doc.part.drop_rel(relationship.rId)
    for style in ['Normal', 'Heading 1', 'Heading 2', 'Heading 3']:
        try:
            doc.styles[style].font.name = '맑은 고딕'
            doc.styles[style]._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '맑은 고딕')
        except KeyError:
            pass
    doc.core_properties.title = 'INDUSTRY RADAR 공식 기획·설계 v2'
    doc.core_properties.subject = '14개 개발 가능일·120개 상장기업·AI/RAG Must'
    doc.core_properties.author = 'INDUSTRY RADAR 팀 (실명 미정)'
    doc.core_properties.last_modified_by = 'INDUSTRY RADAR'
    doc.add_heading('INDUSTRY RADAR', 0)
    doc.add_paragraph('유사 기업 사례 기반 AI 신사업 추천 서비스 · 설계 v2 · 2026-12-10')
    doc.add_paragraph('검토용 작성본. 구미1반 3조(제공 양식 파일명 기준). 서비스 미구현. 실제 날짜·팀원명·500개 인정 단위 미정. 600건/500건은 목표이며 실제 검증은 5개사·15건이다.')
    doc.add_heading('0. 팀 구성', 1)
    table(doc, [['구분', '이름', '역할'], ['지역/반/조', '구미1반 3조', 'master의 제공 양식 파일명 기준'], ['팀장/PM', '미정', '대표 제출·계약 조율 (확정 필요)'], ['담당 A', '미정', '데이터·구조화·임베딩·추천·변화·AI/RAG·평가'], ['담당 B', '미정', '인증·기업/커뮤니티 API·Vue·RAG UI·E2E']])
    sections = [
        ('1. 프로젝트 개요', ['PROJECT_PLAN.md', 'REQUIREMENTS.md', 'USER_STORIES.md', 'AI_DESIGN.md', 'BENCHMARKING.md']),
        ('2. 작업 분해 및 계획', ['DEVELOPMENT_PLAN.md']),
        ('3. 데이터 탐색', ['DATA_PIPELINE.md', 'RECOMMENDATION.md', 'RAG.md']),
        ('4. 프로젝트 구조', ['ARCHITECTURE.md', 'ERD.md', 'USE_CASE.md', 'GIT_SECURITY.md']),
        ('5. 화면 설계', ['UI_UX.md']),
    ]
    for title, files in sections:
        doc.add_page_break()
        doc.add_heading(title, 1)
        for file in files:
            markdown(doc, file)
        if title.startswith('2.'):
            tasks = load_tasks()
            table(doc, [list(tasks[0])] + [list(t.values()) for t in tasks])
            doc.add_paragraph('간트차트 작성본: outputs/작성본/구미1반_3조_간트차트.xlsx. 실제 개발일 입력 전이며 상태·진행률은 계획이다.')
        if title.startswith('4.'):
            for name in ['ERD-v2', 'use-case']:
                doc.add_picture(str(DESIGN / (name+'.png')), width=Inches(6.1))
                doc.add_paragraph('편집 원본: '+('ERD.dbml' if name=='ERD-v2' else 'design/use-case.puml')+' · SVG/PNG는 같은 설계 기준')
        if title.startswith('5.'):
            doc.add_picture(str(DESIGN / 'wireframes-v2.png'), width=Inches(6.1))
    doc.add_page_break()
    doc.add_heading('6. API 명세', 1)
    markdown(doc, 'API.md')
    api = yaml.safe_load((DOCS/'openapi.yaml').read_text(encoding='utf-8'))
    for path, item in api['paths'].items():
        for method, op in item.items():
            if method not in {'get','post','patch','delete'}:
                continue
            doc.add_heading(op['x-api-id']+' '+op['summary'], 2)
            request = op.get('requestBody', {}).get('content', {}).get('application/json', {})
            success = {code: value for code, value in op['responses'].items() if code.startswith('2')}
            rows = [['항목', '내용'], ['Method / Endpoint', method.upper()+' '+path], ['설명', op.get('description','')], ['인증', '회원 + unsafe CSRF' if op.get('security') else '공개 (unsafe에는 CSRF)'], ['요청 파라미터', json.dumps(op.get('parameters', []), ensure_ascii=False)], ['Request body', json.dumps(shape(request.get('schema',{}), api['components']['schemas']), ensure_ascii=False)], ['Response body', json.dumps({code:shape(v.get('content',{}).get('application/json',{}).get('schema',{}),api['components']['schemas']) if 'content' in v else v for code,v in success.items()}, ensure_ascii=False)], ['HTTP/예외', ', '.join(op['responses'])+' · 공통 JSON 오류, 204는 body 없음'], ['관련 요구사항', ', '.join(op.get('x-service-requirements', [])) or 'TRACEABILITY/API.md 참조']]
            table(doc, rows)
    doc.add_heading('부록: 요구사항 추적·미해결 계약', 1)
    markdown(doc, 'TRACEABILITY.md')
    doc.add_paragraph('기존 세부 계약의 미정/변경 이력은 docs/OPENAPI_REVIEW.md를 함께 검토한다. 최종 제출 전 Word/Excel 실제 앱에서 재계산·레이아웃·그림·페이지를 확인한다.')
    filename = OUT/'구미1반_3조_INDUSTRY_RADAR.docx'
    doc.save(filename)
    return filename


def excel(template):
    book = load_workbook(template)
    sheet = book.worksheets[1]
    tasks = load_tasks()
    calendar = book.create_sheet('개발일 입력')
    calendar.append(['개발일', '실제 날짜 (미정)', '안내'])
    for n in range(1,15):
        calendar.append([f'D{n}', None, '중복 없이 오름차순 입력. 주말/휴일은 팀 확정 기준.'])
        calendar.cell(n+1,2).number_format='yyyy-mm-dd'
    validation=DataValidation(type='custom',formula1='OR(B2="",AND(ISNUMBER(B2),B2>0,COUNTIF($B$2:$B$15,B2)=1,OR(ROW()=2,AND(ISNUMBER(B1),B2>B1))))')
    validation.errorTitle='날짜 확인'
    validation.error='D1부터 중복 없는 날짜를 오름차순으로 입력하세요.'
    validation.showErrorMessage=True
    calendar.add_data_validation(validation)
    validation.add('B2:B15')
    sheet['B3']='구미1반 3조 (제공 양식 파일명 기준)'
    sheet['H3']='미정'
    sheet['B4']='INDUSTRY RADAR · 14개 개발 가능일 · 설계 v2'
    sheet['H4']=None
    sheet['B5']='=IF(\'개발일 입력\'!B2="","",\'개발일 입력\'!B2)'
    sheet['E5']='=IF(\'개발일 입력\'!B15="","",\'개발일 입력\'!B15)'
    sheet['J7']='개발일 D1~D7'
    sheet['Q7']='개발일 D8~D14'
    for n in range(14):
        from openpyxl.utils import get_column_letter
        sheet.cell(9,10+n,f'=IF(\'개발일 입력\'!B{n+2}="","",\'개발일 입력\'!B{n+2})')
    # Existing style/formulas/CF ranges cover 10:34. Reuse 5 phase +17 task rows.
    detail=book.create_sheet('WBS 상세')
    detail.append(list(tasks[0]))
    for task in tasks:
        detail.append(list(task.values()))
    phase_names=['기획·설계','백엔드 개발','프론트엔드 개발','통합·테스트','발표 준비']
    old_styles = {col:copy.copy(sheet.cell(11,col)._style) for col in range(1,24)}
    for row in range(10,35):
        for col in range(1,24):
            sheet.cell(row,col).value=None
            sheet.cell(row,col)._style=copy.copy(old_styles[col])
    row=10
    for index,phase in enumerate(phase_names,1):
        sheet.cell(row,1,f'{index}.0')
        sheet.cell(row,2,'Phase '+str(index)+'. '+phase)
        for cell in sheet[row][:23]:
            cell.fill=PatternFill('solid',fgColor='E5EDF7')
            cell.font=Font(name='맑은 고딕',bold=True,size=10)
        row+=1
        for task in [t for t in tasks if t['단계']==phase]:
            start,end=int(task['시작일'][1:]),int(task['종료일'][1:])
            values={1:task['WBS ID'],2:task['작업명'],3:task['담당자'],4:f'=IF(\'개발일 입력\'!B{start+1}="","",\'개발일 입력\'!B{start+1})',5:f'=IF(\'개발일 입력\'!B{end+1}="","",\'개발일 입력\'!B{end+1})',6:f'=IF(AND(ISNUMBER(D{row}),ISNUMBER(E{row})),COUNTIFS($J$9:$W$9,">="&D{row},$J$9:$W$9,"<="&E{row}),{task["기간"]})',7:0,8:'시작 전',9:task['선행 작업']}
            for col,value in values.items():
                sheet.cell(row,col,value)
            sheet.cell(row,7).number_format='0%'
            sheet.row_dimensions[row].height=34
            for col in [4,5]:sheet.cell(row,col).number_format='yyyy-mm-dd'
            row+=1
    rate=DataValidation(type='decimal',operator='between',formula1=0,formula2=1)
    rate.showErrorMessage=True
    rate.error='진행률은 0~1 사이 숫자입니다.'
    sheet.add_data_validation(rate)
    rate.add('G10:G34')
    # Original CF status/progress/bars/today/weekend and frozen panes retained.
    sheet.print_area='A1:W43'
    guide=book.worksheets[0]
    guide['B3']='14개 개발 가능일 일정. 실제 날짜는 개발일 입력 시트에 확정 후 기입.'
    guide['C13']='개발일 입력 B2:B15가 타임라인과 작업 날짜에 연결됩니다. 비연속 날짜를 허용합니다.'
    guide['C24']='기간은 실제 입력한 개발일 개수이며 날짜 미정이면 계획 기간(1~2일)을 표시합니다.'
    guide['C34']='기능 완료는 수용 조건과 리뷰 통과. 현재 값은 모두 계획(시작 전/0%)입니다.'
    guide['C46']='D12부터 새 선택 기능 추가를 멈추고 평가·오류 수정에 집중합니다.'
    expansion=book.create_sheet('처리 확대 계획')
    expansion.append(['단계','대상 기업 수','사람 작업/기계 처리 구분','시작일','종료일','실제 논리 보고서','의미 검수','추천 가능','RAG 검색 가능','비용/크레딧','게이트'])
    for count,gate in [(10,'표본 토큰·시간·산업·표 구조 측정'),(20,'표현·주체·단위·정정 검토'),(50,'재개·중복·검색·비용 추정 갱신'),(120,'600건 목표·500건 유효 검수, 미달 기록')]:
        expansion.append([f'{count}개사',count,'수집 실행/기계 대기/의미 검수 별도',None,None,None,None,None,None,None,gate])
    for sh in [calendar,detail,expansion]:
        sh.freeze_panes='A2'
        sh.auto_filter.ref=sh.dimensions
        for cell in sh[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='214F77')
        for col in sh.columns:
            letter=col[0].column_letter
            sh.column_dimensions[letter].width=min(70,max(16,max(len(str(c.value or '')) for c in col)*1.25))
            for cell in col:cell.alignment=Alignment(vertical='top',wrap_text=True)
    book.calculation=CalcProperties(calcId=191029,fullCalcOnLoad=True,forceFullCalc=True)
    book.properties.creator='INDUSTRY RADAR 팀 (실명 미정)'
    book.properties.lastModifiedBy='INDUSTRY RADAR'
    filename=OUT/'구미1반_3조_간트차트.xlsx'
    book.save(filename)
    return filename


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--templates',default=ROOT/'outputs',type=Path)
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    templates=[next(args.templates.glob('*.docx')),next(args.templates.glob('*.xlsx'))]
    diagrams()
    outputs=[word(templates[0]),excel(templates[1])]
    manifest={'design_version':'v2','date':'2026-12-10','status':'검토용 작성본·서비스 미구현·날짜/이름 미정','source_hash_normalization':'UTF-8 text with LF newlines (Git checkout CRLF independent)','templates':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in templates},'sources':{str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_text(encoding='utf-8').encode('utf-8')).hexdigest() for p in sorted(DOCS.glob('*.md'))+[DOCS/'WBS.csv',DOCS/'ERD.dbml',DOCS/'openapi.yaml']},'outputs':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in outputs}}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for output in outputs:print(output.name,output.stat().st_size)


if __name__=='__main__':
    main()
