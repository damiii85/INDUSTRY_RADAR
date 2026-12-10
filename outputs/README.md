# 제공 양식과 작성본

master commit `dd0d4c0`에서 사용자 제공 양식 2개를 가져왔다. 기존 외부 폴더 양식과 SHA-256이 일치함을 확인했으며 이 폴더를 재생성의 기본 입력으로 사용한다. 원본은 수정하지 않는다.

| 구분 | 파일 |
|---|---|
| 제공 원본 | [프로젝트 양식](구미1반_3조_프로젝트명.docx) · [간트 양식](구미1반_3조_간트차트.xlsx) |
| 검토용 작성본 | [INDUSTRY RADAR 기획서](작성본/구미1반_3조_INDUSTRY_RADAR.docx) · [14일 간트](작성본/구미1반_3조_간트차트.xlsx) |
| 무결성 | [manifest](작성본/manifest.json) |

구미1반 3조는 제공 파일명 기준이다. 개인 이름·PM·실제 개발 날짜·마감·핵심 데이터 인정 단위는 미정이다. 작성본은 서비스 미구현/목표 수량을 명시하며 Word·Excel 실제 앱의 최종 배치·재계산 검토가 필요하다.

설치한 문서 전용 도구 환경에서 저장소 루트 기준 `python docs/tools/build_submission.py`, 이어서 `python docs/tools/validate_design.py`를 실행한다. 자세한 조건은 [제출 안내](../docs/submission/README.md)를 따른다. 공식 PDF 원본은 이 폴더에 추가하지 않는다. docs 브랜치 공유이며 master 직접 push나 공식 제출 완료를 뜻하지 않는다.
