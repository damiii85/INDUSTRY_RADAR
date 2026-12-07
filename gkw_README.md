# INDUSTRY RADAR — 개발 방향과 착수 안내

2026-12-07 4차 설계 반영. README.md의 기존 서비스 기획을 유지한다. 사전 환경·OpenDART·AI/RAG 기술 검증은 종료하고 **최종 설계를 팀과 검토하는 단계**다. 승인 전 서비스 기능·모델·마이그레이션은 만들지 않는다.

## 1. 목표와 MVP

2인·약 3주(15 작업일), 팀원 첫 프로젝트다. Django/DRF/Vue 학습을 통합하며 데이터 처리·AI 구조화·추천·RAG 역량을 강화한다. 프론트/백엔드를 사람별로 고정 분리하지 않고 기능 단위로 API·화면·테스트를 맡는다.

핵심 흐름: 기업 검색 → 상세 → 현재/과거 유사 기업 → 사업 변화 타임라인 → 신사업 검토 후보 → 공시 근거 → 선택 범위 RAG.

MVP는 회원가입/로그인, 기업 검색/기본정보, 현재 유사 기업, 과거 유사 기업, 타임라인, 실제 확장 사례 기반 검토 후보, 공시 원문/추천 근거, 기업·사례 범위 RAG의 8기능이다. 신사업 추천은 성공 예측이 아니다. 재무 차트·관심 기업·보고서 다운로드·자유 입력 기업 분석·대화 저장은 선택/후속 기능이다.

## 2. 확정한 기술 방향과 현재 상태

| 영역 | 방향 | 현재 |
|---|---|---|
| 백엔드 | Python 3.12.10, Django 5.2 LTS, DRF | 가상환경·기본 프로젝트 구성 |
| 프론트 | Vue 3/Vite, Pinia/Axios/Router | Vue/Vite 최소 화면만, 나머지 승인 후 설치 |
| DB | PostgreSQL 16.16 + pgvector 0.8.7 | DB만 Docker Compose, named volume |
| AI | gpt-6-luna / text-embedding-3-small(1536) | 실제 GMS 호출·JSON·임베딩 확인 |
| 데이터 | OpenDART, requests/lxml/Python, Management Command | 15건 파일 검증, 서비스 명령은 미구현 |
| 추천 | 정제 사업/제품 cosine, 승인 사례 연결 | 현재/과거 실험. 기술 가중합은 미확정 |
| RAG | 섹션+분할, 키워드/벡터 RRF, 블록 확장·인용 검사 | 개발셋 실제 검증, 서비스 미구현 |
| 테스트 | pytest/pytest-django 목표 | 현재 unittest 기반, 승인 후 의존성 추가 |
| 협업 | GitLab MR, 개인 작업 브랜치→develop→master | 현재 develop 기준선 공유 선행 필요 |

Django/Vue는 로컬, DB만 Docker다. Node는 frontend/.nvmrc의 24.18.0/npm 11.16.0을 따른다. 실제 버전 고정 파일을 공유하고 각자 .env·독립 DB를 사용한다. LangChain/LangGraph/Redis/Celery/FastAPI/MSA/Kubernetes/추가 외부 데이터 API는 보류한다.

## 3. 검증 결과를 설계에 반영

- 5개 자동차부품 기업×2023~2025 보고서 15건 확보. 제품/기술 표와 XML 보정·정정 버전 처리가 필요하다.
- 구조화 13/15는 **기계적 검사 통과**이며 의미 승인 완료가 아니다. 근거 없는 정보는 null/unknown, 잘못된 ID/인용은 노출하지 않는다.
- 반복 사례를 보수적으로 묶으면 6개 사업군으로 추천 품질 일반화에는 부족하다. 후보가 없을 때 억지로 생성하지 않는다.
- 가중 유사도에 가격/서식 문장이 영향을 줬다. 제품·기술 정제 전 가중치를 확정하지 않는다.
- 개선 RAG 인용 23/23 일치는 개발셋 결과다. 새 평가 질문/팀원 검토가 필요하고 성공률·정확도 100%로 표현하지 않는다.
- 과거 추천은 기준일 이하 공시 버전과 선택 연도의 특징만 사용한다. 최신 정정본으로 과거 누락을 몰래 채우지 않는다.

## 4. 개발 시 단일 기준 문서

| 문서 | 기준 내용 |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | MVP·앱 책임·문서 지도·기존 초안 변경 |
| [docs/ERD.md](docs/ERD.md) | 기본 User+도메인 7모델, 버전·부분 날짜·검증·벡터 |
| [docs/API.md](docs/API.md) | 세션/CSRF·15개 endpoint·JSON·오류·화면 |
| [docs/DATA_PIPELINE.md](docs/DATA_PIPELINE.md) | 단계별 입출력·실패·재실행·공통 seed |
| [docs/RECOMMENDATION.md](docs/RECOMMENDATION.md) | 현재/과거·cutoff·신규성·중복·부족 처리 |
| [docs/RAG.md](docs/RAG.md) | 검색 범위·RRF·Top5·원문·제한·평가 |
| [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) | 화면·역할·15일·MR·마이그레이션·인수 |

실제 구현은 기존 accounts/companies/benchmark/industry_radar를 재사용한다. views는 HTTP, serializers는 검증/직렬화, services는 외부 API·분석, models는 저장 책임이다. 빈 파일/새 앱/범용 추상화를 미리 늘리지 않는다. 기본 User와 기존 auth/vector migration은 유지한다.

## 5. 팀원 시작 순서와 협업

[INSTALLATION.md](docs/INSTALLATION.md) → [SETUP.md](docs/SETUP.md) → [DAILY_WORKFLOW.md](docs/DAILY_WORKFLOW.md). 기존 설치를 불필요하게 반복하지 않고 문제가 나면 [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)를 본다. 처음부터 PC/BIOS/WSL을 구성하는 절차는 팀원 PC 미실행 안내이고, 실제 검증 결과는 [ENVIRONMENT_CHECK.md](docs/ENVIRONMENT_CHECK.md)에 보존한다.

기능 역할은 근우가 데이터/구조화/추천 및 해당 Vue 흐름, 팀원이 인증/기업 검색/타임라인·근거 및 해당 API를 중심으로 맡고 RAG/평가/통합은 짝 작업한다. 상세 소유자·의존 관계는 DEVELOPMENT_PLAN.md가 기준이다. 공통 모델/설정/migration/API 변경은 사전 공유한다.

master/develop 직접 push 금지, feature/fix/docs/refactor 브랜치와 MR을 사용한다. release/hotfix는 이번 MVP에서 생략한다. 현재 원격 기준선 공유 전이므로 기존 초안의 develop 생성/push 예제를 무작정 실행하지 않는다. 사용자 요청 없이 agent가 commit/push/MR 병합/원격 변경/강제 명령/데이터 삭제를 하지 않는다.

## 6. 보존할 검증 자료와 남은 위험

[DART_VALIDATION.md](docs/DART_VALIDATION.md), [AI_VALIDATION.md](docs/AI_VALIDATION.md), [RAG_VALIDATION.md](docs/RAG_VALIDATION.md), scripts 및 data 파일은 검증 이력으로 보존한다. data/raw·processed와 비밀값은 Git 제외다. .env를 덮어쓰지 않고 .env.example에는 안전한 변수/예시만 둔다. 원문 XML/LLM 출력은 신뢰하지 않는 데이터로 처리한다.

남은 위험은 GMS 계정 한도/잔액, 의미 검토가 필요한 사실, 제한된 사례/과거 원문, 표 정제, 팀원 PC 재현, 배포 대상 미정이다. 원문·모델·임베딩 차원을 추측하거나 미실행 테스트를 성공으로 쓰지 않는다. 이번 설계 검토·승인 후 공통 모델/인증 계약→작은 재현 데이터→기업/근거→추천→RAG 순으로 기능 개발한다.
