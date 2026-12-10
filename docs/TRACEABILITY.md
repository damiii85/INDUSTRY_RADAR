# 요구사항 추적 v2

2026-12-10. 공식→서비스→스토리→수용 조건→ERD/API/화면→WBS→테스트를 연결한다. 테스트 ID는 향후 구현·인수 추적용이며 통과 기록이 아니다. 모든 서비스 기능은 미구현이다. API ID는 API.md/openapi.yaml과 동일하다.

| 공식 ID | 서비스 ID | 스토리·AC | 모델 | API | 화면 | WBS | 테스트 |
|---|---|---|---|---|---|---|---|
| F1202/07/08 | IR-COMP-01 | US-01·AC-01 | Company | API-06 | 검색 | 2.2/2.4/3.1 | T-US-01 |
| F1204/07/08 | IR-COMP-02 | US-02·AC-02 | Company/Report | API-07/08 | 기업 상세 | 2.2/3.1 | T-US-02 |
| F1209 | IR-REC-01 | US-03·AC-03 | Snapshot | API-13 | 상세 유사 기업 | 2.5/3.3 | T-US-03 |
| F1205/07/09 | IR-CHANGE-01 | US-04·AC-04 | Case/Observation | API-09/10/11 | 상세 타임라인 | 2.6/3.3 | T-US-04 |
| F1209/11 | IR-AI-01 | US-05·AC-05 | Snapshot/Case/Observation | API-14 | 상세 후보 | 2.6/3.3 | T-US-05 |
| F1208 | IR-EVID-01 | US-06·AC-06 | SourceBlock/Report | API-12 | 근거 drawer | 2.6/3.3 | T-US-06 |
| F1202/08,NF1202 | IR-AUTH-01 | US-07·AC-07 | User/Session | API-01~05 | 로그인/가입 | 2.2/2.4/3.1 | T-US-07 |
| F1202/05/08,NF1202 | IR-COMM-01/02 | US-08·AC-08 | Post/Comment/Company/User | API-16~25 | 커뮤니티 4경로 | 2.2/2.4/3.2 | T-US-08 |
| F1204/05/09/11 | IR-DATA-01/STRUCT-01/VECTOR-01 | US-09·AC-09 | Company/Report/Block/Snapshot/Case/Observation/Chunk | 운영자 명령, 공개 수집 API 없음 | 상태는 기업 상세 | 2.1/2.3/4.1 | T-US-09 |
| F1207/08/11,NF1202 | IR-RAG-01 | US-10·AC-10 | Chunk/Block/Report | API-15 | 상세 RAG | 2.10/3.5/4.1 | T-US-10 |

## 산출물·비기능 추적

| 공식/서비스 | 산출물·수용 조건 | WBS | 검증 |
|---|---|---|---|
| F1201 | PROJECT_PLAN의 문제·사용자·차별점 | 1.1/1.2 | 제출 문서 대조 |
| F1203 | ARCHITECTURE·A/B·기존 앱 책임 | 1.1/1.2 | 코드 현황/설계 구분 |
| F1205 | ERD.md/DBML/ERD-v2.svg | 1.1 | PK/FK/제약·미정 검사 |
| F1206 | USE_CASE·use-case.puml/svg | 1.2 | actor·경계·권한·관계 대조 |
| F1207,IR-NF-04 | UI_UX·wireframes-v2.svg·UX-01~05 | 3.1/3.2/3.3/3.5/4.2 | 키보드·포커스·URL·상태·모바일 |
| F1210 | WBS.csv·제출 XLSX | 1.2/5.1/5.2 | 작업 1~2일·선행·담당 중복·수식 |
| F1212 | BENCHMARKING | 1.2 | URL·참고점·차별점·미검증 구분 |
| NF1201,IR-NF-05 | GIT_SECURITY·README | 전 단계/5.2 | 실제 브랜치·커밋·MR·회고·캡처 |
| NF1202,IR-NF-01 | GIT_SECURITY·AC-07/08/10 | 2.2/2.4/4.2 | 비밀·CSRF·서버 인가·입력·로그 |
| IR-NF-02 | DATA_PIPELINE·AC-09 | 2.1/2.3/4.1 | 재실행·재개·manifest·수량 |
| IR-NF-03 | AI_DESIGN/RAG·AC-10 | 2.10/4.1 | 불일치 인용·범위 밖 근거 차단 |
| IR-NF-06 | AI_DESIGN·비용/usage 기록 | 2.3/2.6/2.10/4.1 | 실제 토큰·크레딧·지연·오류 |

## 진행 상태 기록 규칙

설계 문서 작성, 기계 검사, 사람 의미 검수, 실제 구현·테스트, 데이터 목표 달성을 분리한다. 미실행 테스트를 성공으로 표시하지 않는다. 기능 MR마다 위 테스트 ID의 실제 파일/케이스·결과·seed 버전을 추가하고 WBS 상태와 같은 완료 기준을 쓴다. 새 기능은 공식 ID·서비스 ID부터 추가한다.
