# 최신 제출물

2026-12-11 제공받은 `12-pjt`의 최신 기획서·API 요약·DBML·ERD·Use Case·화면 설계로 교체했다. 외부 원본은 수정하지 않았다. 작업 저장소에서는 아래 파일 한 벌만 유지하고 이전 자동 생성 작성본·빈 양식은 제거했다.

| 자료 | 파일 |
|---|---|
| 기획서 | [구미1반_3조_INDUSTRY_RADAR.docx](구미1반_3조_INDUSTRY_RADAR.docx) |
| 간트차트 | [구미1반_3조_간트차트.xlsx](구미1반_3조_간트차트.xlsx) |
| 제출용 API 요약·ERD 원본 | [API.md](API.md) · [ERD.dbml](ERD.dbml) |
| ERD·Use Case | [ERD.png](ERD.png) · [UseCase.png](UseCase.png) |
| 화면 | [화면설계](화면설계) |
| 출처·현재 파일 해시 | [manifest.json](manifest.json) |

개발할 때는 [팀 안내](../START_HERE.md)와 [상세 API](../docs/API.md)·[DB 계약](../docs/ERD.md)을 따른다. 제출 API는 같은 25개 동작의 요약이며 개발 계약의 별도 버전이 아니다. 제출물 변경도 개발 계약과 맞추고 제출 마감에 최종 대조한다.

제공 간트의 빈값 비교·기간 수식을 수정하고 14개 개발일 입력 시트·17개 세부 WBS를 적용했다. 이름/PM은 고근우·박예담으로 반영했고 실제 날짜는 비워 뒀다. GUI에서 최종 배치·재계산·인쇄는 별도 확인해야 한다. Word 기획서는 최신 제공본 그대로이고, 기존 생성 도구로 긴 초안을 다시 덮어쓰지 않는다. 현재 서비스 미구현·수집량 목표와 실제 실적을 구분한다.

문서 도구 환경(PyYAML·python-docx·openpyxl·openapi-spec-validator)에서 `python docs/tools/validate_docs.py`로 링크·API·WBS·한글 필드 설명·현재 제출물 무결성을 읽기 검증할 수 있다. 서비스 requirements를 변경할 필요는 없다.
