# 최종 개발 설계안과 문서 안내

> 2026-12-14 회원 입력 기능 설계 보완: 내 회사 자기소개 기반 추천은
> [ACCOUNT_ONBOARDING.md](ACCOUNT_ONBOARDING.md)와 [AI.md](AI.md)를 따른다.
> 아래 ‘사용자 자유 입력 기업 분석은 선택/후속’은 이전 설계다. 기존 accounts 프로필을
> 재사용하고 benchmark에 MemberAnalysis/AIUsageEvent와 회사 분석 GET/POST를 구현했다.
> 0001_initial migration은 적용했다. 공시용 CompanySnapshot과 사용자 진술을 분리하며 신규 앱·작업 큐는 도입하지 않는다.
> 기존 앱 책임 표의 benchmark ‘결과 저장 테이블 없음’도 이 추가 설계에서는 적용하지 않는다.

2026-12-11 문서 통합. 서비스는 미구현이다. 세부 미정은 OPENAPI_REVIEW를 따른다. 아래 기능·모델·관리 명령·화면은 아직 구현되지 않았다. 실행과 협업은 [START_HERE.md](../START_HERE.md), 검증 이력은 [ENVIRONMENT_CHECK.md](validation/ENVIRONMENT_CHECK.md)를 따른다. 서비스 개요는 루트 README.md에 둔다.

## 1. MVP와 경계

MVP는 공시 수집·LLM 구조화·임베딩·회원가입/로그인/로그아웃·기업 연결 게시글/댓글 CRUD·작성자 권한·페이지네이션, 기업 검색/기본정보, 현재/과거 유사 기업, 사업 변화 타임라인, 실제 확장 사례 기반 신사업 검토 후보, 공시 근거, 선택 기업·사례 범위의 RAG다. 추천은 성공 가능성 예측이 아니다. 원문 공개는 보고서 링크·근거 문장 제공을 뜻하며 보고서 파일 다운로드 기능과 다르다.

재무 차트·관심 기업·보고서 다운로드·대화 저장·사용자 자유 입력 기업 분석은 선택/후속 기능이다. 비수집 기업은 검색 결과에서 분석 미지원으로 표시하고 웹 요청 안에서 즉석 수집·구조화하지 않는다. 120개사·2021~2025·600건 수집/500건 이상 유효 목표와 근거 승인 수량을 따로 관리한다.

| 결정 기준 | 검증 결과 | 설계 반영 |
|---|---|---|
| 원문 확보 | 5사×3년 15건, 정정 그룹 5개 | 접수번호 버전 보존·논리 그룹과 문서 버전 분리 |
| 구조화 | 최초 11/15, 재검증 후 13/15 기계 검사 통과 | 형식/인용 검증과 의미 승인을 분리, 미승인 제외 |
| 사례 | 보수적 6개 사업군 | 반복 연도는 같은 사례, 성공 확률 없음 |
| 유사도 | 제품·R&D 표 제외 시 서식 문장이 점수에 영향 | 표 포함 제품/기술 정제, 검증 전 가중합 미채택 |
| RAG | 최초 인용 4/21 → 개선 23/23 | 하이브리드 검색·부모 블록·허용 ID·인용 검사 |
| AI/DB | 두 모델 및 1536차원 SQL 검증 | 모델/차원/입력 해시를 목적별로 관리 |

검증 상세는 [DART_VALIDATION.md](validation/DART_VALIDATION.md), [AI_VALIDATION.md](validation/AI_VALIDATION.md), [RAG_VALIDATION.md](validation/RAG_VALIDATION.md)에 남긴다. 작은 개발용 평가셋의 수치를 일반 정확도로 홍보하지 않는다.

## 2. 실행 구성

```mermaid
flowchart LR
    U[브라우저 Vue] -->|상대 경로 /api| V[Vite 개발 프록시]
    V --> D[Django DRF 로컬]
    D --> P[Docker PostgreSQL pgvector]
    D -->|질문·답변·후보 설명| G[GMS]
    C[수동 Management Command] --> O[OpenDART]
    C --> F[data 원문 파일]
    C --> G
    C --> P
```

DB만 Compose, Django는 로컬 Python 3.12, Vue는 로컬 Node 24.18.0에서 실행한다. 모델은 gpt-6-luna / text-embedding-3-small(1536차원)이다. 데이터 처리는 requests/lxml/Python, 검색은 SQL exact cosine+Python 키워드 점수/RRF를 우선한다. LangChain/LangGraph/Redis/Celery/FastAPI/새 외부 API는 보류한다.

현재 설치는 Django 5.2.20/DRF 3.16.1/Vue 3/Vite 6.4.6, PostgreSQL 16.16/pgvector 0.8.7이다. Pinia/Axios/Router 및 pytest/pytest-django는 **확정한 목표 스택이지만 아직 의존성에 없다**. 승인 후 관련 MR에서 버전을 확인·고정해 추가한다. 현재 오프라인 테스트는 scripts 16개+설정 3개이며 pytest 검증 완료로 바꿔 쓰지 않는다.

Vite 설정의 현재 `/api → http://127.0.0.1:8000` 프록시는 Host 기본 동작을 유지한다. 향후 인증 MR에서 `http://127.0.0.1:5173` 및 `http://localhost:5173`를 명시적인 CSRF 신뢰 origin으로 설정하고 POST까지 검증한다. CORS 무조건 허용이나 csrf_exempt로 해결하지 않는다. 개발 중 두 호스트를 섞지 않는다. 배포는 Vue 정적 결과와 `/api`를 같은 HTTPS origin으로 제공하는 단일 서버 구성을 목표로 하되 호스팅·도메인은 미정이다. Vite 프록시는 배포 서버가 아니다.

## 3. 기존 앱의 책임

| 앱 | 책임 | 의존 방향 |
|---|---|---|
| accounts | Django 기본 User 기반 인증·세션·CSRF | 분석 앱에 의존하지 않음 |
| companies | 기업 원장·기본정보·검색·DART HTTP 클라이언트 | 다른 도메인 모델을 소유하지 않음 |
| industry_radar | 보고서·블록·스냅샷·사례/단계·청크, 오프라인 처리·RAG·InsightPost/InsightComment | Company를 참조 |
| benchmark | 현재/과거 유사도·신사업 후보 계산, 결과 저장 테이블 없음 | companies/industry_radar를 읽음 |
| common | 필요한 공통 예외/메타데이터 검증 함수만 | 새로운 앱 등록/범용 프레임워크로 확장하지 않음 |

`/api/companies/{id}/reports/`, `/changes/`, `/cases/`는 URL상 기업 하위지만 분석 데이터의 소유 뷰는 industry_radar다. companies 모델에서 industry_radar를 역참조 import하지 않도록 URL routing에서 위임한다. views는 HTTP, serializers는 검증/응답, services는 수집·분석을 담당한다. 검증 scripts는 보존하고 필요한 함수만 테스트와 함께 점진적으로 옮긴다.

## 4. 문서별 단일 기준

| 문서 | 소유 내용 |
|---|---|
| [ERD.md](ERD.md) | 필드·관계·상태·무결성·버전·벡터 저장 |
| [API.md](API.md) | HTTP 계약·인증·오류·JSON·화면 매핑 |
| [DATA_PIPELINE.md](DATA_PIPELINE.md) | 오프라인 단계·재시도·관리 명령·공통 데이터 재현 |
| [AI.md](AI.md) | 구조화·현재/과거 추천·검색·RAG·출처·비용·평가 |
| [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) | Vue 구조·기능별 분담·14일 일정·MR·완료 기준 |
| [START_HERE.md](../START_HERE.md) | 설치 준비·Docker/로컬 DB·서버 기동·DB/API 변경・Git |
| [TROUBLESHOOTING.md](validation/TROUBLESHOOTING.md) | 실제 문제와 미검증 해결 절차 구분 |

## 5. 기존 초안에서 명확해진 점

- custom User를 추가하지 않고 이미 마이그레이션된 Django 기본 User를 유지한다. 로그인은 username, 세션+CSRF가 권고안이며 최종 방식은 팀·배포 origin 확인 전이다. JWT 라이브러리를 추가하지 않는다.
- BusinessChange 한 행에 비교 전후 보고서·단계를 모두 넣는 초안 대신 BusinessCase+CaseObservation으로 반복 사례와 단계 관찰을 분리한다.
- 근거 테이블과 임베딩 전용 테이블을 각각 늘리지 않는다. 원문 블록은 별도 저장하고 근거는 블록 ID·offset JSON으로 참조한다. 스냅샷/청크에 각각 목적별 벡터를 둔다.
- 하이브리드 검색을 선택 기능에서 MVP 검색 방식으로 올린다. 검증되지 않은 기술별 가중합은 최종 점수식에서 제외한다.
- 현재 `models.py`/URLs는 비어 있다. 문서에 있는 API·세션 설정·관리 명령·화면은 승인 후 구현한다. 기존 DB 삭제/마이그레이션 초기화가 필요한 결정은 없다.

승인 후 순서는 공통 모델·인증 계약 → 작은 공통 데이터셋 적재 → 기업 상세/근거 → 스냅샷/사례 → 추천 → RAG → 통합/배포다. 위험과 일정 축소 기준은 DEVELOPMENT_PLAN.md에서 관리한다.

## v2 문서 지도·구현 경계

PROJECT_PLAN은 확정 범위, REQUIREMENTS/USER_STORIES/TRACEABILITY는 공식→기능→AC→테스트, UI_UX는 화면·상태·경로, AI_DESIGN은 프롬프트·출력, GIT_SECURITY는 협업·보안의 기준이다. 기존 앱을 재사용하고 community 새 앱을 만들지 않는다. services를 parsing/extraction/retrieval/community 등 실제 기능으로 분리하되 범용 Job 프레임워크를 만들지 않는다.

추천 설명은 적격 사례에서만 온라인 GMS 보조 생성한다. 오프라인 구조화·임베딩은 관리 명령이다. 전체 보고서 즉석 수집·구조화를 웹 요청에 넣지 않는다. 산업 분류는 검색/설명용이며 같은 산업 강제 필터가 아니다. Docker 불가 팀원은 같은 PostgreSQL/pgvector 설치·마이그레이션·벡터/seed를 별도 검증한다. 현재 Compose가 기존 검증 경로다.
