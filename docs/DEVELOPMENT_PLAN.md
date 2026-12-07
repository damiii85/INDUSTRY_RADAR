# 2인 3주 개발·협업 계획

상태: 설계 승인 전 계획. 이번 단계는 문서 작성까지이며 기능 구현을 시작하지 않았다. 기술·서비스 범위는 [ARCHITECTURE.md](ARCHITECTURE.md), API/모델 변경은 [API.md](API.md)/[ERD.md](ERD.md)가 기준이다.

## 1. 화면·컴포넌트·상태

기본 페이지는 4개만 둔다. `/`는 기업 검색, `/companies/:id`는 분석 통합 상세, `/login`, `/signup`이다. 별도의 /analysis 페이지는 만들지 않고 기업 상세의 탭/패널로 합친다. 사례 선택은 `?case=8`, 연도·현재/과거 탭은 query에 보존해 뒤로 가기/새로고침을 지원한다. 화면의 상태는 DB 승인 상태를 그대로 설명하고 로딩·빈 결과·오류를 구분한다.

| 화면/영역 | 주요 컴포넌트 | 데이터/API |
|---|---|---|
| 검색 `/` | CompanySearchForm, CompanyList, CompanyCard | companies 목록, debounce·요청 취소, 비수집 표시 |
| 상세 기본 | CompanyHeader, YearSelector, AnalysisStatus | 회사·보고서, 기준연도/as_of 표시 |
| 현재/과거 탭 | SimilarCompanyList, SimilarCompanyCard | benchmark/similar, 선정 근거·matched_year |
| 타임라인 | BusinessTimeline, StageBadge | changes, 실제 날짜와 관찰 연도 구분 |
| 검토 후보 | CandidateList, BusinessCasePanel | recommendations/cases, 신규성·단계·미확인 |
| 근거 drawer | EvidenceCard, SourceDrawer | evidence, 공시 링크·원문·섹션·버전 |
| RAG 패널 | RagScopeBar, RagQuestionForm, RagAnswer | 회사/연도/사례 명시, citations·unknown·재시도 |
| 인증/공통 | AuthForm, NavBar, LoadingState, EmptyState, ErrorMessage | signup/login/logout/me/csrf |

Composition API를 유지한다. 재사용은 실제 둘 이상의 사용처가 있을 때만 한다. 테이블 라이브러리/디자인 시스템/범용 동적 폼은 도입하지 않는다. stage/unknown의 표시 문구·색상은 한 상수 파일에서 관리하고 성공/실패 색상으로 임의 이분하지 않는다.

Pinia: `auth`는 user·csrf_token·initialized와 인증 작업, `analysis`는 선택 기업·기준연도/as_of·탭·선택 사례·RAG scope를 관리한다. API 결과는 회사/연도/mode/as_of 키별로 구분한다. 폼 입력/로딩/짧은 답변은 컴포넌트 상태로 두고 모든 원문을 전역 store에 복제하지 않는다. 기업/연도 변경 시 이전 추천/답변을 비우거나 해당 범위 키로 격리한다. 다른 기업 사례를 선택하면 RAG 범위 변경을 명시하고 몰래 혼합하지 않는다.

`src/api/client.js`의 Axios는 baseURL=/api/, credentials, X-CSRFToken, timeout/공통 오류 처리를 담당한다. 도메인별 accounts/companies/benchmark/radar 모듈을 둔다. route guard는 추천/RAG에만 로그인 안내를 주며 기업 검색/공개 근거는 막지 않는다. raw 공시를 v-html로 렌더링하지 않는다. CSS/기존 App 구조는 첫 화면 MR에서 작은 단위로 변경한다.

## 2. 기능 단위 역할

A=근우, B=팀원(이름 미확인). 둘 다 백엔드·프론트·테스트를 맡는다. B에게 쉬운 UI만 몰아주지 않고 데이터 파싱/출처 평가에도 참여하도록 짝 작업을 둔다.

| 작업 묶음 | 주 담당 | 끝까지 맡는 범위 | 상대 역할 |
|---|---|---|---|
| 기업 검색·기본정보 | B | Company·수집 원장 일부·목록/상세 API·검색/헤더 Vue·테스트 | A 계약/파서 리뷰 |
| 인증 | B | 세션/CSRF API·로그인/가입 Vue·보안 테스트 | A 초기 pair 검토 |
| 원문·구조화·사례 | A | 보고서/블록/검사/명령·스키마·검토 CLI | B 표/근거 대조와 작은 파싱 테스트 |
| 타임라인·출처 | B | 읽기 API·타임라인/근거 drawer Vue·정정 표시 | A 모델/시간 경계 리뷰 |
| 현재·과거 추천 | A | similarity/candidate services·API·비교 탭/후보 Vue·테스트 | B 데이터 적합성 평가 |
| RAG | A 중심 pair | A 검색·GMS·검사·RAG 폼 기본, B scope/답변·근거 연동 및 API 오류 처리 | 둘이 20개 신규 질문 채점 |
| 통합·배포·발표 | 공동 | 둘 다 동일 PC 재현·회귀·데모 설명 | 서로 담당 기능 시연 |

공통: 스키마·API/JSON·인증/CSRF·stage/부분날짜·원문 버전·seed manifest·검토 기준·배포 방식. 상대의 공통 파일을 묵시적으로 바꾸지 않는다.

## 3. 선행 관계와 MR 순서

**시작 전:** 미커밋 환경/검증/문서 작업을 소유자가 검토하고, 공유할 파일만 별도 커밋·MR로 게시해야 한다. 이 agent는 commit/push하지 않았다. 현 로컬은 feature/dev-environment, 로컬 develop 없음, origin/master 추적 참조만 확인했다. fetch하지 않았으므로 원격 최신 상태는 별도 확인한다. 팀원이 지금 clone하면 이 문서/환경 파일이 모두 온다고 보장할 수 없다.

환경 bootstrap이 승인·공유된 기준 master를 만든 뒤 유지관리자가 GitLab UI에서 develop을 한 번 생성한다. 이 초기 기준선 확정은 명시적 승인 후 수행하며 일반 개발의 master/develop 직접 push를 허용하는 예외로 확대하지 않는다. 이후 모든 기능 MR 대상은 develop, 최종 배포는 develop→master MR이다.

| 순서 | MR/작업 브랜치 예 | 선행 | 검토 포인트 |
|---|---|---|---|
| 0 | 기존 환경/검증 공유 + docs/final-design | 사용자/팀 승인 | 비밀/원문/venv/node_modules 제외, 설계 합의 |
| 1 | feature/company-model, feature/analysis-models | 0 | Company 먼저, 분석 모델/unique/정정/부분날짜 |
| 2 | feature/auth-session | 0 | sessions·CSRF·Vue 인증, 기본 User 유지 |
| 3 | feature/demo-data-pipeline | 1 | 소수 공통 seed·동일 manifest·idempotent·승인 구분 |
| 4 | feature/company-search | 1 | 실제 검색/상세 화면·API, 원장과 분석 지원 구분 |
| 5 | feature/timeline-evidence | 3,4 | 읽기 API·타임라인/출처, 본문 ID/버전 |
| 6 | feature/similar-companies | 3,4,2 | cosine·현재/과거·cutoff·UI |
| 7 | feature/business-candidates | 5,6 | 사례 중복·자사 기존 사업 제외·unknown |
| 8 | feature/rag-evidence | 5,2,3 | 하이브리드·scope·source enum·예외·Vue |
| 9 | fix/integration-* → 배포 MR | 7,8 | 전체 흐름·신규 평가셋·운영 설정 |

길고 한 번에 합치는 MR 대신 기능 slice를 작게 나누고 API/테스트/화면 검증을 함께 쓴다. PR 문서 초안의 release/hotfix는 2인 MVP에서는 사용하지 않는다. `feature/*`, `fix/*`, `docs/*`, `refactor/*`, MR 용어로 통일한다. 상대 리뷰 없이 master/develop 직접 push·강제 push·이력 재작성·DB 초기화를 하지 않는다.

### 마이그레이션 충돌 방지

Company의 companies 마이그레이션은 B, industry_radar 전체는 A가 소유한다. accounts는 기본 User 재사용, benchmark는 저장 모델 없음. 세션은 Django 내장 migration 적용이다. `industry_radar`의 기존 `0001_enable_vector`를 유지하고 이후 migration은 Company migration dependency를 명시한다. Django가 실제 생성한 번호를 사용하며 문서의 예정 번호로 파일을 꾸미지 않는다.

모델 MR은 한 번에 하나씩 develop에 반영하고 후속 작업자는 최신 migration을 받은 뒤 자기 변경만 생성한다. 충돌하면 순서/필드 의미를 먼저 검토하고 필요할 때만 merge migration을 만든다. 기존 파일 삭제/재번호/DB 삭제/fake 적용으로 우회하지 않는다. 일반 팀원 setup은 migrate만 실행한다. 코드 checkout으로 DB 스키마가 자동 되돌아가지 않는다.

## 4. 15 작업일 일정

날짜가 아닌 착수일 기준 작업일이다. 사전 검증 완료를 다시 구현 기간으로 계산하지 않는다.

| 일 | A(근우) | B(팀원) | 공통 산출/게이트 |
|---:|---|---|---|
| 1 | ERD·분석 모델 검토 | 환경 재현·Company·인증 계약 | 설계 승인, 브랜치/공통 파일 소유 확정 |
| 2 | 보고서/블록/스냅샷 migration | Company migration·세션/CSRF | 모델 MR 순차 병합·빈 DB migrate |
| 3 | 소수 원문 파싱·구조화 입력·검사 | 가입/로그인 API+Vue | auth 동작·실패 경로 |
| 4 | 승인 CLI·작은 demo seed | 기업 검색/기본정보 API+Vue | 동일 manifest 적재·기본 화면 |
| 5 | 제품/기술 표 정제·스냅샷 임베딩 | 보고서 선택·근거 읽기 API | 1사×2년 수직 데이터 흐름 |
| 6 | 사례/관찰·정정 처리 | 타임라인 API+Vue | 실제 계획→공급 근거 연결 |
| 7 | 현재 유사도 API+비교 탭 | 출처 drawer·표 단위·버전 표시 | 첫 E2E: 검색→현재 비교→출처 |
| 8 | 과거 유사도·cutoff·UI | 사례 패널·정정/빈 상태 테스트 | 미래 데이터 배제 회귀 |
| 9 | 후보 추출·신규성·중복 제거 | 후보 카드·A와 데이터 채점 | 8개 MVP 중 RAG 외 흐름 완성 |
| 10 | 청킹·하이브리드 검색 | RAG scope/폼·읽기 연결 | 실제 GMS 1질문 E2E |
| 11 | 생성·인용 검사·API 오류 | RAG 답변/출처·인증/재시도 UI | 근거 없는 답변 차단 |
| 12 | 사례/검색 회귀·비용 기록 | 신규 질문·주체/수치 검토 | RAG·후보 품질 게이트 |
| 13 | 배포 설정안·오프라인 적재 | 통합·반응형·도구 가이드 재현 | 단일 호스트 배포 대상 합의·스테이징 |
| 14 | 오류 수정·시간/비용 점검 | 깨끗한 PC/DB seed·사용 흐름 확인 | pytest/API·Vue build·신규 평가 |
| 15 | 최종 통합·시연 데이터 고정 | 발표·사용 가이드·시연 리허설 | develop→master MR·릴리스 판단 |

배포 서비스/OS/도메인/HTTPS 인증서·비용은 아직 미정이다. 13일에 처음 모델을 고르는 것이 아니라 승인 후 1일에 배포 제약만 확인한다. 실제 배포는 별도 승인받고, DEBUG=False/ALLOWED_HOSTS/쿠키 Secure/CSRF origin/정적 SPA fallback/DB 비공개/원문 경로/backup을 점검한다. Windows 개발 가이드를 운영 배포 절차로 쓰지 않는다. 외부 배포가 불가능하면 재현 가능한 로컬 시연을 최소 인수 조건으로 하고 원격 배포 완료라고 보고하지 않는다.

## 5. 테스트와 MVP 인수 기준

승인 후 pytest/pytest-django를 requirements에 버전 고정하고 기존 unittest 기반 테스트도 수집·실행되게 한다. 테스트 framework 변경을 기능 성공으로 세지 않는다. 새 DB 테스트는 서비스와 다른 test DB에서 실행하고 현재 로컬 개발 데이터를 삭제하지 않는다.

- 인증: 가입·로그인·로그아웃·세션 복원, 익명 POST CSRF, 로그인 후 토큰 갱신, 잘못된 암호/권한.
- 데이터: XML/ZIP 안전성, 정정 원문·processing key, 재실행 중복, 부분 날짜, 불일치 인용 제외, 의미 승인 전 비공개, 모델/차원 일치.
- 추천: 자기/반복 기업 제거, 기준연도·공시일 경계, 최신 정정 미래 유출 금지, 이미 진출 분야 제외/unknown, 부족한 결과를 억지로 채우지 않음.
- RAG: 올바른 scope, 표 단위, 검색에 없던 출처 차단, unknown, GMS 제한/timeout, prompt injection 문서 미실행. 인용 검사와 내용 정확성은 별도 기록.
- 화면: 로그인→검색→상세→현재/과거→타임라인→후보→출처→범위 지정 질문을 둘 다 직접 시연. 로딩/빈/오류/비수집 상태 확인.

MVP 완료는 위 8기능이 같은 seed 버전에서 연결되고 최소 2개 회사×2개 연도 비교와 1개 실제 단계 전환 사례를 양쪽 PC에서 재현하는 것이다. 적은 데이터는 UI에 공개하고 추천 품질 일반화 주장은 하지 않는다. 기업 10개/연도 8개·독립 사례 10개 목표는 품질 확장 계획이며 기능 완성 조건과 분리한다. 새 20질문은 개발셋과 분리하고 알려진 근거 이탈 0건을 출시 조건으로 둔다. 정확성 목표 수치는 새 채점 결과를 보고 합의한다.

## 6. 지연·위험 대응

5일에 데이터 수직 흐름이 안 되면 새 기업 확장을 멈추고 소수 승인 데이터로 UI/API를 끝낸다. 9일에 추천이 없으면 C 가중치·새 scoring 실험을 중단하고 단일 cosine/사례 근거에 집중한다. 11일에 RAG가 불안정하면 문맥 범위를 더 제한하고 검증 실패 답변을 차단한다. 재무 차트·관심 기업·다운로드부터 제외하며 출처/시간 경계/미확인 처리/인증을 잘라내지 않는다.

남은 위험은 GMS 계정 한도·잔액, 미승인 구조화, 제한된 독립 사례, 한국어 표 정제, 엄격 과거 원문 부족, 팀원 환경 재현, 배포 대상 미정이다. 매일 짧게 실제 완료/막힌 점/다음 MR을 공유하고 기능의 책임과 검증 결과를 서로 설명할 수 있게 한다. 이번 문서 검토 후에만 기능 개발을 시작한다.
