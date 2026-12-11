# INDUSTRY RADAR

> 유사 기업 사례 기반 AI 신사업 추천 서비스

**팀원은 [START_HERE.md](START_HERE.md)부터 읽는다.** 실행·DB/API 변경·migration·커밋/MR·ERD 한글 설명을 한 곳에서 본다.

기업의 현재 사업과 다른 기업의 과거 사업을 비교하고 이후 실제 확장 사례·원문 근거·RAG를 제공한다. 추천은 성공 확률·주가/투자 추천이 아니다. Django/DRF·Vue·PostgreSQL/pgvector·OpenDART·SSAFY GMS를 사용한다.

구미1반 3조: 고근우(데이터·AI·추천·RAG), 박예담(인증·기업·커뮤니티·UI/UX). 14개 개발 가능일, 국내 상장기업 120개·2021~2025년·600건 수집/유효 핵심 데이터 500건 이상 목표다. 실제 검증은 5개사·15건이며 공식 인정 단위·전체 처리량·실제 비용은 미확정이다. 업무 모델·API·Vue 서비스는 아직 미구현이다.

## 필요할 때만 여는 개발 기준

| 필요한 내용 | 파일 |
|---|---|
| 내 할 일·실행·변경 협의·Git·ERD 한글 | [팀 개발 안내](START_HERE.md) |
| 전체 범위·공식 요구사항·벤치마킹 | [프로젝트 기획](docs/PROJECT_PLAN.md) |
| 기능·스토리·수용 조건·추적표 | [요구사항](docs/REQUIREMENTS.md) |
| 앱/컴포넌트 책임 | [아키텍처](docs/ARCHITECTURE.md) |
| DB 필드·제약 / 편집 원본 | [ERD](docs/ERD.md) · [DBML](docs/ERD.dbml) |
| HTTP 입력·응답 / 도구용 계약 | [API](docs/API.md) · [OpenAPI](docs/openapi.yaml) |
| DB 확정 전 남은 결정 | [계약 검토](docs/OPENAPI_REVIEW.md) |
| 수집·정정·fixture·수량 | [데이터 파이프라인](docs/DATA_PIPELINE.md) |
| LLM 구조화·추천·벡터·RAG·평가 | [AI 계약](docs/AI.md) |
| 화면·라우트·UX·Use Case | [화면 설계](docs/UI_UX.md) |
| 14일 역할·세부 작업 | [개발 계획](docs/DEVELOPMENT_PLAN.md) · [WBS](docs/WBS.csv) |
| 제출 문서·ERD·화면 이미지 | [최신 제출물](outputs/README.md) |

과거 실제 실험/오류 기록은 [docs/validation](docs/validation)에 보존한다. 처음부터 읽을 필요 없으며 실행 완료 근거가 필요할 때 확인한다. React 프로토타입은 [prototypes](prototypes/README.md)의 참고 소스다.

## 문서 관리

수정은 현재 기준 파일에 반영하고 `_v2`, `_최종`, `_수정본`을 새로 늘리지 않는다. 이전 내용은 Git 이력으로 확인한다. DB/API 변경 시 영향받는 모델·migration·API/OpenAPI·Vue·seed·테스트를 같은 MR에서 맞춘다. 제출물은 outputs 한 곳만 유지한다. 개인 소감·미실행 결과를 지어내지 않는다.
