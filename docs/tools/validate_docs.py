"""Read-only checks for the current documentation/submission layout.

Run from repository root in a documentation environment with PyYAML,
openpyxl, python-docx and openapi-spec-validator. No network/provider/DB calls.
Current API and DBML are checked independently of the submitted snapshots.
"""
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET

import yaml
from docx import Document
from openpyxl import load_workbook
from openapi_spec_validator import validate

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs'


def main():
    results={}
    files=[ROOT/'README.md',ROOT/'START_HERE.md',ROOT/'AGENTS.md',ROOT/'prototypes/README.md']
    files+=list((ROOT/'docs').rglob('*.md'))+list(OUT.rglob('*.md'))
    errors=[];count=0
    for file in files:
        text=file.read_text(encoding='utf-8')
        assert '\ufffd' not in text,file
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',text):
            if re.match(r'^(https?://|mailto:|#)',target):continue
            path=unquote(target.strip('<>').split('#')[0])
            if path and not (file.parent/path).exists():errors.append((str(file.relative_to(ROOT)),path))
            count+=1
    assert not errors,errors
    results['links']=count
    guide=(ROOT/'START_HERE.md').read_text(encoding='utf-8')
    assert guide.count('<details>')==guide.count('</details>')
    assert guide.count('```')%2==0
    for anchor in ['run','change','git','erd']:assert f'<a id="{anchor}"></a>' in guide
    for title in ['DB/API를 바꿔야 할 때','커밋과 MR 규칙']:assert title in guide
    setup=(ROOT/'docs/LOCAL_SETUP.md').read_text(encoding='utf-8')
    convention=(ROOT/'docs/COMMIT_CONVENTION.md').read_text(encoding='utf-8')
    for title in ['Docker로 DB 켜기','Docker 없이 로컬 PostgreSQL','Django와 Vue 켜기','DB 변경 전 백업']:assert title in setup
    assert 'type: 한 일' in convention
    for text in [setup,convention]:
        assert text.count('<details>')==text.count('</details>')
        assert text.count('```')%2==0
    dbml=(ROOT/'docs/ERD.dbml').read_text(encoding='utf-8')
    field_count=0;tables={}
    for m in re.finditer(r'^Table (\w+) \{\n(.*?)^\}',dbml,re.M|re.S):
        fields = re.findall(r'^  "?([\w]+)"? [\w(),]+ \[', m[2], re.M)
        assert fields and len(fields) == len(set(fields)), m[1]
        tables[m[1]]=fields;field_count+=len(fields)
    assert tables
    for a,b,c,d in re.findall(r'^Ref: (\w+)\.(\w+) > (\w+)\.(\w+)',dbml,re.M):assert b in tables[a] and d in tables[c]
    for table, field in re.findall(r'\bref: > (\w+)\.(\w+)', dbml):
        assert field in tables[table], (table, field)
    results['guide_and_erd'] = f'{len(tables)} tables / {field_count} fields / valid FK targets'
    spec=yaml.safe_load((ROOT/'docs/openapi.yaml').read_text(encoding='utf-8'))
    validate(spec)
    http_methods = {'get', 'post', 'put', 'patch', 'delete'}
    api_guide = (ROOT / 'docs/API.md').read_text(encoding='utf-8')
    guide_operations = {
        (path, method.strip().lower())
        for methods, path in re.findall(r'^\| ([A-Z, ]+) `(/api/[^\s`]+)` \|', api_guide, re.M)
        for method in methods.split(',')
    }
    spec_operations = {
        (path, method)
        for path, item in spec['paths'].items()
        for method in item
        if method in http_methods
    }
    assert guide_operations == spec_operations, guide_operations ^ spec_operations
    results['api'] = f'{len(spec_operations)} operations / {len(spec["paths"])} paths / API guide matched'
    with (ROOT/'docs/WBS.csv').open(encoding='utf-8',newline='') as handle:tasks=list(csv.DictReader(handle))
    by_id={t['WBS ID']:t for t in tasks};occupied=set()
    for t in tasks:
        a,b=int(t['시작일'][1:]),int(t['종료일'][1:])
        assert 1<=a<=b<=14 and b-a+1==int(t['기간'])<=2
        for day in range(a,b+1):
            key=(t['담당자'],day);assert key not in occupied;occupied.add(key)
        for predecessor in filter(None,t['선행 작업'].split('/')):assert int(by_id[predecessor]['종료일'][1:])<a
    assert len(tasks)==17 and len(occupied)==28
    assert {t['담당자'] for t in tasks}=={'고근우','박예담'}
    book=load_workbook(next(OUT.glob('*.xlsx')))
    assert book.sheetnames[:3]==['사용 가이드','🗓️ 간트 차트','🔵 샘플 (AI 자소서 코칭)']
    sheet=book.worksheets[1]
    assert sheet['H3'].value=='고근우'
    assert sheet.freeze_panes=='J10' and len(sheet.conditional_formatting)==4
    rows={sheet.cell(r,1).value:r for r in range(10,35)}
    for t in tasks:
        r=rows[t['WBS ID']]
        assert sheet.cell(r,3).value==t['담당자']
        assert 'COUNTIFS' in sheet.cell(r,6).value
        assert '개발일 입력' in sheet.cell(r,4).value
        assert sheet.cell(r,7).value==0 and sheet.cell(r,8).value=='시작 전'
    assert all(book['개발일 입력'].cell(r,2).value is None for r in range(2,16))
    for row in sheet:
        for cell in row:
            if cell.data_type=='f':
                assert cell.value.count('"')%2==0,(cell.coordinate,cell.value)
                assert 'IF($B$5=","' not in cell.value
    assert book.calculation.fullCalcOnLoad
    results['wbs_and_excel']='17 tasks / valid dependencies / no overlap / development dates blank / formula references and CF checked'
    for file in list(OUT.glob('*.docx'))+list(OUT.glob('*.xlsx')):
        with ZipFile(file) as z:
            assert z.testzip() is None
            for name in z.namelist():
                if name.endswith(('.xml','.rels')):ET.fromstring(z.read(name))
    document=Document(next(OUT.glob('*.docx')))
    word_text='\n'.join(p.text for p in document.paragraphs)+'\n'+'\n'.join(c.text for t in document.tables for r in t.rows for c in r.cells)
    assert '고근우' in word_text and '박예담' in word_text
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    for name,digest in manifest['artifacts_sha256'].items():assert hashlib.sha256((OUT/name).read_bytes()).hexdigest()==digest,name
    results['artifacts']='ZIP/XML/hash pass; current supplied Word and images preserved'
    results['unverified']=['Word/Excel GUI layout/recalculation','native PostgreSQL install/start','Docker/server start','live DB/API/GMS','full DBML parser']
    print(json.dumps(results,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
