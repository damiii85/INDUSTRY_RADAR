# INDUSTRY RADAR — 개발 기준 v2

2026-12-10 사용자 승인. **유사 기업 사례 기반 AI 신사업 추천 서비스**. 2명·14개 개발 가능일, 120개 국내 상장기업·2021~2025년·600건 수집/유효 핵심 데이터 500건 이상 목표다. 실적은 기존 5개사·15건이며 공식 데이터 인정 단위·실제 날짜·팀원 이름은 미정이다. AI 구조화·추천·RAG·인용 검증은 팀 Must다.

## 개발 전에 읽기

1. [PROJECT_PLAN](docs/PROJECT_PLAN.md): 승인 통합안·공식 요구사항·미정·타당성.
2. [REQUIREMENTS](docs/REQUIREMENTS.md)·[USER_STORIES](docs/USER_STORIES.md)·[TRACEABILITY](docs/TRACEABILITY.md): 기능·AC·추적.
3. [ARCHITECTURE](docs/ARCHITECTURE.md)·[ERD](docs/ERD.md)·[API](docs/API.md)·[OPENAPI_REVIEW](docs/OPENAPI_REVIEW.md): 앱·저장·HTTP·남은 계약.
4. [DATA_PIPELINE](docs/DATA_PIPELINE.md)·[AI_DESIGN](docs/AI_DESIGN.md)·[RECOMMENDATION](docs/RECOMMENDATION.md)·[RAG](docs/RAG.md): 처리·추천·검색·검증.
5. [UI_UX](docs/UI_UX.md)·[USE_CASE](docs/USE_CASE.md)·[DEVELOPMENT_PLAN](docs/DEVELOPMENT_PLAN.md)·[GIT_SECURITY](docs/GIT_SECURITY.md): 화면·14일·협업.

## 현재 상태

서비스 코드·도메인 모델·업무 API·세션·Vue 화면은 미구현이다. Router/Pinia/Axios·pytest는 아직 의존성에 없다. Python 3.12.10/Django 5.2.20/DRF 3.16.1/Vue 3.5.46/Vite 6.4.6이 설치 확인값이다. DB PostgreSQL 16.16/pgvector 0.8.7과 gpt-6-luna/text-embedding-3-small(1536)은 기존 실행 검증 기록이다. 새 호출·DB 재검증 결과로 쓰지 않는다.

기존 구조화 13/15는 기계 검사이고 의미 승인이 아니다. RAG 인용 23/23은 작은 개발셋 결과다. 성공 확률·전체 정확도·600건 처리량·GMS 실제 비용은 검증되지 않았다. 과거 검증 기록은 AI_VALIDATION/RAG_VALIDATION/DART_VALIDATION에 보존한다.

## 진행

A는 데이터·AI·추천·RAG, B는 인증·기업/커뮤니티 API·Vue·RAG UI·E2E를 중심으로 맡고 상호 리뷰한다. D11 Must 목표, D12~13 평가/수정, D14 문서/발표다. 작은 데이터 전체 흐름을 D5까지 만들고 10→20→50→120개사를 별도 확대한다. 선택 웹 기능부터 줄이고 AI/RAG를 제외하지 않는다.

설치/실행은 INSTALLATION→SETUP→DAILY_WORKFLOW, DB만 Compose를 우선한다. Docker 불가 환경은 같은 PostgreSQL/pgvector의 별도 검증 경로를 쓴다. .env·원문·DB·기존 migration을 보존한다. README의 최초 기획과 React 프로토타입은 참고 자료이며 v2의 범위를 우선한다.

[공식 제출 작성본](docs/submission/README.md)은 미정 정보를 표시한 검토본이다. 공식 PDF 원본은 저장소에 추가하지 않는다. 이번 승인은 문서·산출물·GitLab 공유이며 코드/DB/배포/원격 변경·MR 병합 승인이 아니다.
