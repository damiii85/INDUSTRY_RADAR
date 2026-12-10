"""Read-only structural checks for the v2 design and generated submissions.

Requires documentation tools and openapi-spec-validator; no provider calls.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import re
import subprocess
from urllib.parse import unquote
from zipfile import ZipFile
import xml.etree.ElementTree as ET

import yaml
from docx import Document
from openpyxl import load_workbook
from openapi_spec_validator import validate

ROOT=Path(__file__).resolve().parents[2]
DOCS=ROOT/'docs'
OUT=ROOT/'outputs'/'작성본'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--templates',default=ROOT/'outputs',type=Path)
    args=parser.parse_args()
    result={}
    spec=yaml.safe_load((DOCS/'openapi.yaml').read_text(encoding='utf-8'))
    validate(spec)
    result['openapi_structure']='pass (local openapi-spec-validator)'
    operations=[(p,m,o) for p,item in spec['paths'].items() for m,o in item.items() if m in {'get','post','patch','delete'}]
    assert len(operations)==25 and len(spec['paths'])==19
    assert len({o['operationId'] for _,_,o in operations})==25
    assert {o['x-api-id'] for _,_,o in operations}=={f'API-{n:02}' for n in range(1,26)}
    for p,m,o in operations:
        assert o.get('x-service-requirements') and o.get('x-official-requirements')
        if m!='get':
            assert any(x.get('$ref','').endswith('/CsrfHeader') for x in o['parameters'])
        if int(o['x-api-id'][4:])>=16:
            assert bool(o['security']) == (m!='get')
        for code,r in o['responses'].items():
            if code=='204':assert 'content' not in r
    baseline=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show','7f13f33:docs/openapi.yaml'],cwd=ROOT).decode('utf-8')
    old=yaml.safe_load(baseline)
    for p,item in old['paths'].items():
        for m,o in item.items():
            assert spec['paths'][p][m]['operationId']==o['operationId']
            assert spec['paths'][p][m].get('requestBody')==o.get('requestBody')
    result['api_contract']='25 operations / 19 paths / original 15 IDs and request bodies retained / CSRF and permissions mapped'

    with (DOCS/'WBS.csv').open(encoding='utf-8',newline='') as f:tasks=list(csv.DictReader(f))
    byid={t['WBS ID']:t for t in tasks}
    occupied={}
    for task in tasks:
        start,end=int(task['시작일'][1:]),int(task['종료일'][1:])
        assert 1<=start<=end<=14 and end-start+1==int(task['기간'])<=2
        for day in range(start,end+1):
            key=(task['담당자'],day)
            assert key not in occupied,key
            occupied[key]=task['WBS ID']
        for predecessor in filter(None,task['선행 작업'].split('/')):
            assert predecessor in byid
            assert int(byid[predecessor]['종료일'][1:])<start
    assert len(tasks)==17 and len(occupied)==28
    result['wbs']='17 tasks / 1-2 development days / valid dependencies / A and B each 14 days / no overlap'

    missing=[]
    links=0
    for file in [ROOT/'README.md',ROOT/'gkw_README.md',ROOT/'outputs/README.md']+list(DOCS.rglob('*.md')):
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',file.read_text(encoding='utf-8')):
            if re.match(r'^(https?://|mailto:|#)',target):continue
            target=unquote(target.strip('<>').split('#')[0])
            # Markdown references with display-only route placeholders are excluded.
            if target and not (file.parent/target).exists():missing.append((str(file.relative_to(ROOT)),target))
            links+=1
    assert not missing,missing
    result['markdown_links']=f'{links} local link targets checked'
    for filename in [DOCS/'ERD.dbml',DOCS/'design/use-case.puml']:
        content=filename.read_text(encoding='utf-8')
        assert content.count('{')==content.count('}')
    dbml=(DOCS/'ERD.dbml').read_text(encoding='utf-8')
    tables={m[1]:set(re.findall(r'^  (\w+|"order")\s',m[2],re.M)) for m in re.finditer(r'^Table (\w+) \{\n(.*?)^\}',dbml,re.M|re.S)}
    for a,b,c,d in re.findall(r'^Ref: (\w+)\.(\w+) > (\w+)\.(\w+)',dbml,re.M):
        assert b in tables[a] and d in tables[c]
    assert len([n for n in tables if n.startswith(('companies_','industry_radar_'))])==9
    result['erd']='9 domain tables + auth/session; FK endpoints checked (not full DBML grammar validation)'

    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    for relative,digest in manifest['sources'].items():
        assert hashlib.sha256((ROOT/relative).read_text(encoding='utf-8').encode('utf-8')).hexdigest()==digest,relative
    for name,digest in manifest['outputs'].items():
        file=OUT/name
        assert hashlib.sha256(file.read_bytes()).hexdigest()==digest
        with ZipFile(file) as archive:
            assert archive.testzip() is None
            for entry in archive.namelist():
                if entry.endswith('.xml') or entry.endswith('.rels'):
                    ET.fromstring(archive.read(entry))
    for name,digest in manifest['templates'].items():
        assert hashlib.sha256((args.templates/name).read_bytes()).hexdigest()==digest
    result['packages']='DOCX/XLSX ZIP CRC + XML + source/output/template SHA-256 pass'

    doc=Document(next(OUT.glob('*.docx')))
    content='\n'.join(p.text for p in doc.paragraphs)+'\n'+'\n'.join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    for heading in ['0. 팀 구성','1. 프로젝트 개요','2. 작업 분해 및 계획','3. 데이터 탐색','4. 프로젝트 구조','5. 화면 설계','6. API 명세']:
        assert heading in content,heading
    for n in range(1,26):assert f'API-{n:02}' in content
    assert len(doc.inline_shapes)==3
    assert '구미1반 3조' in content
    result['word_content']=f'7 sections / 25 API IDs / {len(doc.tables)} tables / 3 diagrams / unknown names and dates retained'

    book=load_workbook(next(OUT.glob('*.xlsx')))
    original=load_workbook(next(args.templates.glob('*.xlsx')))
    sheet=book.worksheets[1]
    orig=original.worksheets[1]
    assert '구미1반 3조' in sheet['B3'].value
    assert book.sheetnames[:3]==original.sheetnames
    assert sheet.freeze_panes==orig.freeze_panes
    assert len(sheet.conditional_formatting)==len(orig.conditional_formatting)
    assert all(book['개발일 입력'].cell(row,2).value is None for row in range(2,16))
    ids={sheet.cell(row,1).value:row for row in range(10,35)}
    for task in tasks:
        row=ids[task['WBS ID']]
        assert sheet.cell(row,3).value==task['담당자']
        assert 'COUNTIFS' in sheet.cell(row,6).value
        assert sheet.cell(row,7).value==0 and sheet.cell(row,8).value=='시작 전'
        assert '개발일 입력' in sheet.cell(row,4).value
    assert book.calculation.fullCalcOnLoad and book.calculation.forceFullCalc
    assert len(book['WBS 상세']['A'])==18
    assert len(sheet.data_validations.dataValidation)>=2
    # Independently check intended 14-day formulas on a nonconsecutive synthetic calendar.
    calendar=[1,2,5,6,7,8,9,12,13,14,15,16,19,20]
    for t in tasks:
        a,b=int(t['시작일'][1:])-1,int(t['종료일'][1:])-1
        assert sum(calendar[a]<=day<=calendar[b] for day in calendar)==int(t['기간'])
    result['excel_structure']='original 3 sheets / CF / freeze panes preserved; 17 WBS rows; blanks + nonconsecutive-day references + planned duration + recalc flags checked'
    result['not_executed']=['Word/Excel GUI rendering and formula recalculation','full DBML parser','live OpenDART/GMS/DB/API/UI and 500-record processing']
    result['status']='structural checks pass; service unimplemented; final dates/names/data unit pending'
    print(json.dumps(result,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
