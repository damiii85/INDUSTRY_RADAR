# MVP API 계약 v2

## 게시글 스크랩

- `PUT /api/radar/posts/{id}/scrap/`으로 스크랩하고 `DELETE`로 해제한다. 응답은 `{scrapped}`이며 반복해도 중복되지 않는다. `GET /api/radar/me/scraps/`는 본인의 활성 게시글 스크랩을 최신순으로 페이지 조회한다. 각 항목에는 게시글 ID, 제목, 기업명, 저장 시각이 있다. 게시글 응답의 `scrapped`는 현재 회원 기준이다.

## 저장한 기업 비교 보고서

- 기업 비교 응답의 `comparison_version`, 같은 비교에서 완료한 본인의 `strategy_id`, 기업 ID 두 개, 기준일, 해당하는 사업연도·회계 범위를 `POST /api/benchmark/me/reports/`에 보낸다. 서버는 비교와 AI 전략이 같은 버전인지 확인한 뒤 둘을 함께 저장한다. 비교 결과가 달라졌으면 409로 다시 비교하도록 안내한다.
- `GET /api/benchmark/me/reports/`는 내 보고서 제목 구성 정보와 저장 시각을 페이지 조회한다. `GET /api/benchmark/me/reports/{id}/`는 저장 당시의 비교 결과와 AI 전략을 반환한다. 이전에 저장된 비교 전용 보고서에서는 전략이 null일 수 있다. 동일 회원·비교 버전은 목록에 한 번만 표시된다.
- 비교 화면에서는 외부 AI 전송에 동의한 회원이 두 기업 비교를 시작하면 AI 전략을 이어서 실행한다. 전략 요청에 `comparison_version`이 있으면 서버는 외부 AI 호출 전에 현재 비교와 일치하는지 확인한다.

## 기업 자동완성

`GET /api/companies/suggestions/?q=ㅅㅅㅈㅈ`는 자동완성 후보를 최대 6건 반환한다. `q`는 필수이고 100자까지 받는다. 기업명과 코드의 정확·앞부분 일치, 초성 및 부분 일치를 먼저 보고, 자동완성에서는 입력한 글자가 순서대로 나타나는 이름도 후보에 포함한다. 같은 일치 단계에서는 현재 공시가 있는 기업과 상장 기업을 우선한다. 응답은 `{results: [{id, name, stock_code, corp_code}]}`다. 일반 기업 목록 검색도 초성을 지원한다.

## 회원 회사 정보 기반 AI API 설계

2026-12-14 시나리오 구현. **내 회사 분석 GET/POST는 구현했고 OpenAPI에도 반영했다.**
추천/RAG는 아래 설계 단계이며 아직 구현하지 않았다.
기존 회사 선택형 비교 endpoint는 보존하고 회원 자기소개 입력 경로를 추가한다.
실제 구현 전에 OpenAPI·ERD/DBML·migration·serializer·화면을 이 설계와 함께 갱신한다.
기존 본문의 sessionAuth는 과거 계약이며 실제 회원 API는 JWT Bearer 인증을 따른다.
회사 입력/권한은 [ACCOUNT_ONBOARDING](ACCOUNT_ONBOARDING.md),
계산·비용·실패 규칙은 [AI 시나리오](AI.md#회원-기준-5단계-시나리오-기능-설계)가 기준이다.

| HTTP·경로 | 역할 | 권한·AI 호출 | 현재 상태 |
|---|---|---|---|
| GET/PUT `/api/accounts/me/company/` | 내 회사 정보 조회·저장 | 본인 회원, AI 0회 | 구현됨 |
| GET `/api/benchmark/me/analysis/` | 현재 profile_hash·분석 상태·기존 결과·실행 가능 상태 조회 | 본인 회원, AI 0회 | 구현됨 |
| POST `/api/benchmark/me/analysis/` | 저장한 내 회사 정보로 특징 추출·임베딩 | 회사 입력 회원, 최대 2회 | 구현됨 |
| GET `/api/benchmark/me/recommendations/` | 본인의 마지막 추천 캐시 조회 | 회사 입력 회원, AI 0회 | 신규 설계 |
| POST `/api/benchmark/me/recommendations/` | 과거 유사 기업·이후 사례 계산과 설명 묶음 생성 | 회사 입력+최신 특징 준비, 설명 최대 1회 | 신규 설계 |
| POST `/api/radar/chat/` | 선택한 공시 범위 검색·질의응답 | 회사 입력 회원, 기본 최대 2회 | 기존 설계 경로, 서비스 미구현 |
| GET `/api/companies/`, `/api/companies/{id}/`, `/reports/` | 실제 DB 기업 검색·상세·보고서 메타데이터 | 비회원 가능, AI 0회 | 구현·Vue 연결 완료 |
| GET 기업 변화·사례·근거 경로 | 공개 승인 자료 탐색 | 비회원 가능, AI 0회 | 후속 구현 |

본인 경로에 user_id나 임의 회사 소개를 받지 않는다. 서버가 request.user의 프로필을 읽는다.
클라이언트가 다른 analysis_id를 보내면 소유권을 확인하고 404로 처리한다.
필수 회사 정보는 회사명·사업 소개·산업이며 관심 키워드는 선택이다.
RAG는 최신 회원 특징 생성 성공까지 요구하지 않지만 유효 회사 정보는 요구한다.

### 요청·응답 설계

아래 JSON은 **향후 계약 예시이며 실행 결과가 아니다.** 전체 필드 타입/길이/enum은 구현 시 OpenAPI에 추가한다.

GET 내 분석은 `profile_hash`, `status`, `analysis_id`, `profile_summary`, `limitations`,
`can_run`, `quota`를 반환한다. 정보 미입력도 준비 화면을 표시하도록
status=profile_required로 조회할 수 있다. 실행 POST에서는 409 company_profile_required다.
분석 상태는 profile_required / not_started / running / needs_more_information /
ready_for_comparison / stale / failed로 구분한다. ready_for_comparison은 사용자 진술의
기계 검사 완료이며 공시 사실의 전문가 승인이 아니다.

회사 분석 POST:

```json
{"expected_profile_hash":"<GET에서 받은 현재 해시>","external_ai_consent":true}
```

현재 입력 해시가 다르면 409 profile_changed로 중단하며 새 정보를 다시 확인하게 한다.
실행 안내를 확인하지 않으면 AI를 호출하지 않는다. 비밀번호·이메일·닉네임은 전송하지 않는다.
완료 응답은 `analysis_id`, `status`, `profile_hash`, `current_business`, `interests`,
`missing_information`, `limitations`, `cache_hit`를 포함한다. 각 추출값에는 원본 자기소개
필드명·char_start/char_end·정확한 quote를 포함한다. 입력 불충분은 200
needs_more_information이며 임베딩을 생략한다. 실제 API 오류는 5xx로 구분한다.

추천 POST:

```json
{
  "analysis_id": 7,
  "expected_profile_hash": "<현재 프로필 해시>",
  "candidate_years": [2021, 2022, 2023, 2024],
  "as_of": "2026-12-14",
  "limit": 3,
  "external_ai_consent": true
}
```

candidate_years는 지원하는 과거 스냅샷 연도 중 1~5개, limit은 1~5다. 현재 자기소개에
reference_year나 rcept_no를 가짜로 부여하지 않는다. 각 후보는 일치 과거 보고서와 이후
관찰 보고서를 구분해서 반환한다. as_of 이후 문서는 두 단계 모두 제외한다.

응답은 `query`(source=member_profile, analysis_id, profile_hash, entered_at, as_of,
candidate_years), `data_version`, `results`, `unknown_novelty_results`, `excluded`,
`warnings`, `cache_hit`를 포함한다. results 항목은 과거 기업/연도/보고서·유사도·
당시 사업·확장 분야·승인 사례·사건 시점·단계·근거·AI 설명으로 구성한다.
unknown_novelty_results는 ‘처음 진출할 분야인지 추가 확인 필요’ 그룹이다.
추천은 서버가 고정하고 AI는 순위를 바꾸지 않는다. AI 설명 실패는 계산 결과를
유지한 200+explanation.status=unavailable+warning으로 반환한다.
전체 데이터가 미준비면 409 analysis_not_ready, 적격 사례만 없으면 200 빈 결과다.

RAG는 기존 company_id/years/case_id/as_of/question 범위를 유지하고
`request_key`를 추가 설계한다. 동일 사용자의 같은 request_key는 같은 본문 해시와
범위에만 사용할 수 있고 다르면 409 request_key_conflict다. 완료 결과는 짧은 기간
재전송에 재사용한다. 초기 보존 시간 제안은 15분이며 만료 후 정리한다. 이는 대화
이력 영구 저장 기능이 아니다. AIUsageEvent에는 질문 해시·임시 response_cache·expires_at을
두고 원본 질문 전문은 기본적으로 저장하지 않는다. 저장 필드는 migration에 포함했지만
RAG 재전송 처리·TTL 정리 기능은 아직 구현하지 않았다.

### 공통 예외·비용 전제

| HTTP·코드 | 조건 | 화면 처리 |
|---|---|---|
| 401 authentication_required | 익명/만료 인증 | 로그인 후 안전한 내부 경로 복귀 |
| 409 company_profile_required | 회사 필수 정보 없음 | 회사 설정으로 안내 |
| 409 profile_changed / profile_analysis_required | 입력 변경/맞춤 특징 미준비 | 최신 입력 확인·분석 시작 |
| 409 analysis_in_progress | 같은 회원 유료 요청 진행 중 | 진행 상태 조회, 중복 실행 금지 |
| 409 analysis_not_ready | 추천 데이터 공개 세트 미준비 | 자료 준비 안내, 즉석 수집 금지 |
| 429 ai_quota_exceeded | 서버 사용량 한도 소진 | 사용 가능 시각·한도 표시 |
| 502 citation_validation_failed | 허용하지 않은 ID/인용 불일치 | 답변 공개 차단·수동 재시도 안내 |
| 503 ai_unavailable / 504 ai_timeout | GMS 오류/시간초과 | 안전한 안내, 자동 반복 금지 |

캐시 소유권·입력/데이터 버전 유효성을 먼저 확인한 후 실제 유료 실행에만 예약·한도를 적용한다.
단순 GET과 공개 조회는 어떤 상태에서도 GMS 호출을 일으키지 않는다. 신규 설계는 동기 응답으로
시작하고 진행 중 상태를 GET으로 확인하며 별도 작업 큐가 있는 것처럼 202 완료를 약속하지 않는다.
timeout 후 공급자 과금 여부는 불명일 수 있다. 오류 메시지에 공급자 본문·인증키·서버 경로를 넣지 않는다.

현재 분석 API의 일일 한도는 MEMBER_AI_ANALYSES_PER_DAY(기본 2)이며 실패·시간초과 시도도
사용량에 포함한다. actual_calls는 실제 청구 확정 횟수가 아닌 공급자 호출 시도 횟수다.
한도·다음 KST 초기화 시각은 GET quota에서 확인한다. 입력 변경 중 완료된 결과는 stale로 표시한다.
기존 마이페이지 회사 입력 아래 분석 시작·동의·결과·입력 변경·한도·오류 화면을 연결했다.
상태 조회/새로고침/회사 저장은 POST 분석을 실행하지 않는다. 토큰 401만 한 번 갱신하며
AI 서비스 502/503/504는 자동 재시도하지 않는다.

### 공개 기업 API·화면 연결 (2026-12-14)

GET companies는 이름/종목코드 부분 일치·고유번호 정확 일치, supported_only,
industry(저장된 분류 또는 코드 정확 일치), year(수집 보고서 연도)를 받는다.
page_size 기본 20/최대 50이며 next/previous는 상대 API 링크다. 없는 페이지는 404다.
filters에 전체 저장 기업의 업종 선택지와 유효 수집 보고서 연도를 반환한다.

analysis_status는 ready / review_required / data_pending / no_reports다. 현재 유효·비철회
보고서의 승인 활성 스냅샷이 있으면 ready, 검토 대기 스냅샷이 있으면 review_required다.
available_years는 승인 활성 스냅샷의 연도이고 collected_years는 수집 보고서의 연도다.
두 집계 모두 연도 내림차순이다. 추천·RAG 준비 여부를 이 값으로 보장하지 않는다.
검토 전 facts·특징·벡터·원문 저장 경로·다른 회원 정보는 공개 API에 포함하지 않는다.

보고서는 as_of(KST 날짜 포함) 안에서 기업/사업연도/보고서 종류별 최신 버전을 선택한다.
현재 is_current 플래그로 과거 선택을 대신하지 않으며, 철회된 최신 버전 뒤에 과거본을
부활시키지 않는다. include_versions=true는 비선택 버전도 메타데이터로 반환한다.
detail.profile은 공개 표시 항목 5개만 반환한다. 검색·상세·보고서는 외부 API 호출이 없다.

2026-12-14 조사 흐름 보완: reports.business_overview는 파싱 검증을 통과한 공개 원문
사업개요 문단(최대 2,000자), 절 제목·연도·접수번호·출처·문자 범위·잘림 여부를 반환한다.
준비된 문단이 없으면 null이다. 검토 전 AI facts를 공개하는 기능이 아니며, 화면에
‘공시 원문 발췌·전체 기업 요약 아님’을 표시한다. 기본정보는 현재 개황, 발췌는 선택 연도다.
본문 해시가 다르거나 quarantined인 블록은 발췌에서 제외한다.
활성 파서가 있으면 해당 버전, 없으면 현재 파서의 개별 검증 문단만 사용한다.

> JWT 인증 구현 완료 범위와 현재 요청/응답은 [AUTH_API.md](AUTH_API.md)를 따른다. 아래 세션 기반 인증 상세·OpenAPI의 인증 응답은 이전 계약이며 사용하지 않는다. 회원가입·로그인·갱신·로그아웃·내 정보 6개 endpoint가 연결됐다. 업무 API는 아직 별도 구현 대상이다.

> 2026-12-11 변경 승인: 회원 인증은 JWT, 닉네임·내 회사 정보 및 구글 로그인 최초 설정을 도입한다. 상세 입력·보안·구현 순서는 [회원·회사 입력 기준](ACCOUNT_ONBOARDING.md)을 따른다. 아래 세션/CSRF 로그인 응답과 기존 OpenAPI는 이전 계약이며 JWT 구현 전에 갱신해야 한다. 현재 JWT·구글 인증은 미구현이다.

상태: 2026-12-10 통합 범위 사용자 승인, 세부 미정은 OPENAPI_REVIEW 참조, **모두 미구현**. 현재 config.urls는 비어 있다. 아래 JSON은 계약 예시이며 id/offset/점수는 미래 seed 예시다. 실제 DB 응답·실행 성공을 뜻하지 않는다. 공시 접수번호/짧은 양산 문구는 검증한 현대위아 원문 예를 사용한다. 데이터 상태와 선택 규칙은 [ERD.md](ERD.md), [AI.md](AI.md), [AI.md](AI.md)를 따른다.

## 1. 공통 규칙

- 경로 `/api/`, trailing slash 유지, JSON UTF-8. PK 양의 정수, corp_code 문자열 8자리, rcept_no 문자열 14자리. 응답은 snake_case다.
- 날짜 `YYYY-MM-DD`, datetime ISO-8601. as_of는 **KST 날짜 inclusive**이며 생략하면 서버 현재 KST 날짜. 미래 as_of는 400. 부분 사건 날짜는 `{value,precision}` 또는 null이다.
- 모든 enum/수치 범위/알 수 없는 요청 필드는 serializer에서 검증한다. JSON 요청 body 최대 32KiB, text 질문 1~1,000자, years는 중복 제거한 1~3개 사업연도. 비밀키·클라이언트 임베딩·원문 URL 입력은 받지 않는다.
- 목록은 page=1, page_size=20(최대 50), `{count,next,previous,results}`. next/previous는 상대 API URL 또는 null. 목록 정렬 기준은 각 항목에 고정한다.
- public 읽기는 공개된 ready 데이터만, 계산 POST는 로그인 필수. 모든 unsafe POST/PATCH/DELETE에 CSRF 적용. 운영자 승인/수집용 공개 API는 만들지 않는다.
- 리소스 미존재는 404, 리소스는 있으나 분석 미준비는 409다. 부분 후보 누락은 200+warnings. 비동기 작업이 없으므로 202/job_id/polling 계약은 없다.

오류 형식(모든 뷰·CSRF·DRF 예외에 공통 적용 예정):

```json
{"error":{"code":"validation_error","message":"요청 값을 확인해 주세요.","fields":{"reference_year":["사업연도를 확인해 주세요."]},"request_id":"example-request-id"}}
```

| HTTP | code 예 | 의미 |
|---|---|---|
| 400 | validation_error, invalid_scope | 형식/필터/사례 소유 기업 불일치 |
| 401 | authentication_required, invalid_credentials | 로그인 필요·자격 불일치 |
| 403 | csrf_failed, permission_denied | CSRF/운영 권한 |
| 404 | not_found | 없는 기업·사례·근거 |
| 409 | analysis_not_ready, historical_version_missing, reference_unavailable | 승인·원문·임베딩·연도 부족 |
| 429 | rate_limited | 서비스 자체 호출 제한, Retry-After 초 헤더 |
| 502 | citation_validation_failed | 원문 인용 검증 실패, 답변 노출 차단 |
| 503 | ai_unavailable | GMS 인증/모델/한도/일시 오류. 비밀 세부정보는 제외 |
| 504 | ai_timeout | 공급자 응답 시간 초과 |

DRF SessionAuthentication의 기본 unauthenticated 응답이 항상 401인 것은 아니다. 인증 MR에서 예외 처리를 통일해 위 계약을 테스트한다. CSRF middleware의 HTML 오류도 JSON으로 통일한다. user 존재 여부·공급자 오류 원문·서버 경로는 노출하지 않는다.

### 인증과 CSRF

Django 기본 username/session+CSRF 권고안이며 최종 인증 방식·origin은 미정이다. GET csrf로 토큰/쿠키를 받고 Axios는 credentials와 `X-CSRFToken`을 보낸다. signup/login은 익명 POST에도 csrf_protect를 강제한다. 로그인 시 토큰이 회전하므로 새 csrf_token을 응답하고 store에서 갱신한다. 비밀번호는 Django validator로 최소 8자, 숫자 전용·너무 흔한 값·사용자 정보 유사성을 검사할 예정이며 validator 설정도 구현 MR 범위다. frontend localStorage에 비밀번호/세션 키/API 키를 저장하지 않는다. [Django CSRF 안내](https://docs.djangoproject.com/en/5.2/howto/csrf/)와 [CSRF 토큰 회전](https://docs.djangoproject.com/en/5.2/ref/csrf/) 참고.

## 2. 엔드포인트 목록

| Method / URL | 인증 | 소유 App | 화면 |
|---|---|---|---|
| GET /api/accounts/csrf/ | 불필요 | accounts | 앱 초기화·인증 폼 |
| POST /api/accounts/signup/ | 불필요+CSRF | accounts | 회원가입 |
| POST /api/accounts/login/ | 불필요+CSRF | accounts | 로그인 |
| POST /api/accounts/logout/ | 필요+CSRF | accounts | 공통 헤더 |
| GET /api/accounts/me/ | 필요 | accounts | 사용자 store |
| GET /api/companies/ | 불필요 | companies | 기업 검색 |
| GET /api/companies/{id}/ | 불필요 | companies | 기업 상세 |
| GET /api/companies/{id}/reports/ | 불필요 | industry_radar | 상세·연도 선택 |
| GET /api/companies/{id}/changes/ | 불필요 | industry_radar | 타임라인 |
| GET /api/companies/{id}/cases/ | 불필요 | industry_radar | 기업의 사례 목록 |
| GET /api/radar/cases/{id}/ | 불필요 | industry_radar | 사례 패널·근거 |
| GET /api/radar/evidence/{id}/ | 불필요 | industry_radar | 근거 drawer |
| POST /api/benchmark/similar/ | 필요+CSRF | benchmark | 현재/과거 탭 |
| POST /api/benchmark/recommendations/ | 필요+CSRF | benchmark | 신사업 검토 후보 |
| POST /api/radar/chat/ | 필요+CSRF | industry_radar | 선택 범위 RAG |

## 3. 인증 상세

### GET /api/accounts/csrf/

query/body 없음. 200, CSRF cookie를 설정한다. CSRF token은 인증 비밀키 예시가 아닌 응답 형태 placeholder다.

```json
{"csrf_token":"<masked-csrf-token>"}
```

### POST /api/accounts/signup/

query 없음. body의 email만 선택이다. 중복 username·password mismatch는 400. 가입 성공은 자동 로그인하지 않고 로그인 화면으로 이동한다.

```json
{"username":"radar_member","password":"<사용자가 입력>","password_confirm":"<동일 값>","email":"member@example.com"}
```

201:

```json
{"user":{"id":1,"username":"radar_member","email":"member@example.com"}}
```

### POST /api/accounts/login/

body `{username,password}`, query 없음. 200+HttpOnly session cookie. 자격 불일치는 401 동일 문구, CSRF 실패 403.

```json
{"user":{"id":1,"username":"radar_member","email":"member@example.com"},"csrf_token":"<rotated-masked-token>"}
```

### POST /api/accounts/logout/

body `{}`, query 없음. 200, 세션 종료. 익명 401, CSRF 403. 다음 POST 전에 csrf bootstrap을 다시 실행한다.

```json
{"detail":"로그아웃되었습니다."}
```

### GET /api/accounts/me/

query/body 없음. 200 `{user:{id,username,email}}`, 익명 401. 프론트 앱 시작 시 세션 복원에 사용한다.

## 4. 기업·보고서·사례·근거

### GET /api/companies/

query: q(0~100자), supported_only(bool, default false), page/page_size. q는 이름/종목코드 부분 일치·corp_code 정확 일치, 정렬 name/corp_code. body 없음, 400은 잘못된 query.

```json
{"count":1,"next":null,"previous":null,"results":[{"id":2,"corp_code":"00106623","name":"현대위아","stock_code":"011210","industry_code":"303","is_supported":true,"analysis_status":"ready","available_years":[2023,2024,2025]}]}
```

### GET /api/companies/{id}/

query/body 없음. 404는 기업 미존재. 기본정보 조회는 분석 미준비여도 200이다.

```json
{"id":2,"corp_code":"00106623","name":"현대위아","stock_code":"011210","industry_code":"303","profile":{"corp_name_eng":"HYUNDAI WIA","acc_mt":"12"},"profile_fetched_at":"2026-12-07T09:00:00Z","is_supported":true,"analysis_status":"ready","available_years":[2023,2024,2025]}
```

### GET /api/companies/{id}/reports/

query: year(선택), as_of, include_versions(bool default false), page/page_size. 기본은 연도별 cutoff 유효본, 버전 포함 시 모든 공개 버전과 selected 표시. 정렬 fiscal_year 내림차순/filed_at 내림차순. body 없음. 기업 없음 404, query 오류 400. 보고서 없으면 빈 목록이다.

```json
{"count":1,"next":null,"previous":null,"results":[{"id":20,"fiscal_year":2025,"period_end":"2025-12-31","rcept_no":"20260317000785","filed_at":"2026-03-17T00:00:00+09:00","filed_at_precision":"date","is_correction":false,"selected":true,"analysis_state":"ready","source_url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260317000785"}]}
```

### GET /api/companies/{id}/changes/

query: from_year/to_year(생략 시 지원 범위, 역전 불가), as_of, case_id(선택), page/page_size. body 없음. 승인된 관찰만, 반복 사건을 묶는다. 정렬 표시 사건 날짜 구간 시작→최초 관찰일→id. 실제 날짜 불명은 observation 공시일로 정렬하되 event_date=null 유지. 잘못된 case 소유 범위 400, 없음 404, 정정 처리 중 409.

```json
{"count":1,"next":null,"previous":null,"results":[{"case_id":8,"event_key":"hvac-pv5-production","title":"공조시스템 양산","stage":"production_supply","event_date":{"value":"2025-07","precision":"month"},"observed_fiscal_year":2025,"observed_at":"2026-03-17T00:00:00+09:00","order_received":null,"production_confirmed":true,"revenue_confirmed":null,"evidence":[{"source_block_id":501,"quote":"2025년 7월부터 PV5 차종에 탑재되어 양산을 시작하였습니다.","rcept_no":"20260317000785","fiscal_year":2025,"section_path":["II. 사업의 내용","7. 기타 참고사항"],"source_url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260317000785"}],"supporting_report_ids":[20]}]}
```

### GET /api/companies/{id}/cases/

query: as_of, stage(선택·stage enum), page/page_size. body 없음. 정렬 최신 승인 관찰 공개일 내림차순/case_key. 사례 미존재는 빈 목록, 회사 404, query 400.

```json
{"count":1,"next":null,"previous":null,"results":[{"id":8,"company_id":2,"case_key":"thermal-management","title":"열관리 사업 확장","first_observed_fiscal_year":2023,"first_event_date":null,"latest_stage":"production_supply","revenue_confirmed":true,"detail_url":"/api/radar/cases/8/"}]}
```

revenue_confirmed=true는 해당 사업군 일부 제품의 승인 매출 근거가 있다는 뜻이며 공조 제품 자체의 매출을 뜻하지 않는다. UI는 관찰별 product_label과 근거를 보여 주어 범위를 혼동하지 않는다.

### GET /api/radar/cases/{id}/

query as_of만, body 없음. 미승인/없는 사례 404, 기준일 자료 없음은 409. 타임라인은 changes 계약과 같은 observation 배열이다.

```json
{"id":8,"company_id":2,"company_name":"현대위아","case_key":"thermal-management","title":"열관리 사업 확장","existing_business":"자동차 부품·엔진·모듈","expansion_business":"냉각수 모듈·공조시스템","first_observed_fiscal_year":2023,"first_event_date":null,"subject":{"kind":"issuer","name":"현대위아","corp_code":"00106623"},"observations":[{"product_label":"PV5 공조시스템","stage":"production_supply","event_date":{"value":"2025-07","precision":"month"},"revenue_confirmed":null,"evidence":[{"source_block_id":501,"quote":"2025년 7월부터 PV5 차종에 탑재되어 양산을 시작하였습니다.","rcept_no":"20260317000785","fiscal_year":2025,"section_path":["II. 사업의 내용","7. 기타 참고사항"],"source_url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260317000785"}]}]}
```

### GET /api/radar/evidence/{id}/

id는 SourceBlock PK. query start/end는 둘 다 주거나 둘 다 생략, Unicode code point offset이며 생략하면 첫 [0,min(total_length,20000)) 조각. max 20,000자 fragment, 음수/범위 밖 400. 긴 블록은 총 길이와 next_start로 분할 조회한다. body 없음. quarantined·공개 불가 블록 404. 오래된 정정 전 블록도 출처 대조가 가능하되 버전 상태를 표시한다.

```json
{"source_block_id":501,"company_id":2,"company_name":"현대위아","fiscal_year":2025,"rcept_no":"20260317000785","section_path":["II. 사업의 내용","7. 기타 참고사항"],"kind":"paragraph","text":"요청한 원문 구간","start":0,"end":10,"total_length":10,"next_start":null,"is_superseded":false,"source_url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260317000785"}
```

위 text/offset은 형태 예시이며 실제 길이를 보장하는 데이터가 아니다. 화면은 HTML로 직접 렌더링하지 않는다.

## 5. 유사 기업·검토 후보

### POST /api/benchmark/similar/

query 없음. body: company_id 필수, mode=current|historical 필수, reference_year 선택, as_of 선택, limit=1~5 기본 5. 401/403/400/404/409 가능. 본인 기업 제외·같은 후보 기업 중복 제거 후 점수 내림차순이다.

```json
{"company_id":1,"mode":"historical","reference_year":2025,"as_of":"2026-12-07","limit":5}
```

200:

```json
{"query":{"company_id":1,"reference_year":2025,"rcept_no":"20260309001878","mode":"historical","as_of":"2026-12-07"},"algorithm_version":"cosine-business-product-v1","embedding_model":"text-embedding-3-small","dimensions":1536,"eligible_company_count":4,"results":[{"company_id":2,"name":"현대위아","matched_year":2024,"matched_report_id":19,"rcept_no":"20250313000158","similarity_score":0.7162,"reason":{"kind":"shared_approved_features","shared_tags":["자동차 모듈"],"technical_transferability":"unknown","query_source_block_ids":[301],"candidate_source_block_ids":[451]}}],"excluded":[{"code":"snapshot_not_approved","count":1}],"warnings":[{"code":"small_sample","message":"작은 표본의 비교 결과입니다."}]}
```

예시의 query_source_block_ids는 query 보고서, candidate_source_block_ids는 matched_report_id의 블록만 허용한다. 이후 사례의 블록을 과거 후보 특징 근거로 사용하지 않는다. 공통 태그가 없으면 shared_tags=[] 및 kind=semantic_text_only. 근거 없이 태그를 생성하지 않는다. eligible_company_count는 중복 제거한 적격 회사 수다. results가 비어도 200+no_eligible_candidates warning. 쿼리 입력 부족은 409다.

### POST /api/benchmark/recommendations/

query 없음. body는 similar와 같고 mode는 기본 historical. limit은 1~5. 401/403/400/404/409. 내부에서 같은 유사도 계약과 승인 사례를 사용한다. ‘진출 성공’ 필드와 성공 확률은 없다.

```json
{"company_id":1,"mode":"historical","reference_year":2025,"as_of":"2026-12-07","limit":5}
```

200:

```json
{"query":{"company_id":1,"reference_year":2025,"as_of":"2026-12-07","mode":"historical"},"algorithm_version":"case-candidates-v1","results":[{"expansion_tag":"thermal-management","title":"열관리 확장 사례 검토","novelty":"unknown","similarity_score":0.7162,"supporting_cases":[{"case_id":8,"company_id":2,"matched_year":2024,"latest_stage":"production_supply","technical_relation":"unknown","detail_url":"/api/radar/cases/8/"}],"caution":"양산 근거는 있으나 자사 신규성과 기술 전이 가능성은 확인이 필요합니다."}],"excluded_existing_business_count":0,"warnings":[{"code":"novelty_unverified","message":"자사 신규성 확인이 필요합니다."}]}
```

같은 사업 분야는 supporting_cases로 묶는다. novelty는 new_to_query/unknown만 기본 후보에 노출하고 known_existing은 제외한다. unknown을 new_to_query로 승격하지 않는다. 이후 사건일이 불명하면 supporting_cases에 subsequent_event=unknown과 주의를 표시하고 확인된 이후 진입 사례로 세지 않는다. 비슷한 기업만 있고 이후 적격 사례가 없으면 200 빈 results+no_supported_cases.

## 6. RAG

### POST /api/radar/chat/

query 없음. body: company_id 필수, years 필수(사업연도 1~3개), case_id 선택, question 필수 1~1000자, as_of 선택. 브라우저가 보낸 문서/벡터/출처 URL은 사용하지 않는다. 화면에서 case를 고르면 해당 사례 기업으로 company_id 범위를 명시적으로 전환한다.

```json
{"company_id":2,"years":[2025],"case_id":8,"question":"공조시스템은 언제 양산을 시작했나요?","as_of":"2026-12-07"}
```

200:

```json
{"answer":"2025년 7월부터 PV5에 탑재되어 양산을 시작했습니다.","unknown":false,"scope":{"company_id":2,"years":[2025],"case_id":8,"as_of":"2026-12-07"},"citations":[{"source_block_id":501,"quote":"2025년 7월부터 PV5 차종에 탑재되어 양산을 시작하였습니다.","rcept_no":"20260317000785","fiscal_year":2025,"section_path":["II. 사업의 내용","7. 기타 참고사항"],"source_url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260317000785"}],"retrieval":{"strategy":"section-split-hybrid-rrf-v1","top_k":5,"returned_chunks":3},"request_id":"example-request-id"}
```

근거 없음은 200 `{answer:"선택한 공시에서 확인할 수 없습니다.",unknown:true,scope:...,citations:[],retrieval:...,request_id:...}`. 이는 오류가 아니다. 없는 리소스 404, 회사/사례 불일치 400, 미처리 보고서 409, 인증 401/403, 호출 제한 429, 인용 검사 502, GMS 오류 503, timeout 504를 구분한다. timeout을 ‘공시에 없음’으로 바꾸지 않는다. 선택 범위를 자동 넓히지 않는다.

## 7. 프론트 계약 테스트

목록 빈 상태, 비수집 기업, 다른 연도 fallback 금지, 401 로그인 이동, 403 CSRF 재확인(쓰기 자동 무한 재전송 금지), 409 처리 대기, 429 재시도 안내, 502/503/504 수동 재시도를 구분한다. source URL은 서버 생성값만 새 탭으로 열며 원문 text는 이스케이프한다. nullable 수치/단계를 0/실패/성공으로 바꾸지 않는다. 실제 구현 MR에서 serializer 예시 fixture와 API 테스트를 함께 추가하고 이후 변경은 양쪽 담당자가 계약을 먼저 갱신한다.


## 8. v2 변경·추적

기존 15개 operation 유지 + 커뮤니티 10개 = 25개 operation, 19개 path다. 아래 API ID는 openapi.yaml x-api-id와 동일하다. 별도의 문서 도구 endpoint는 업무 API 수에 포함하지 않는다. 모두 미구현이다. body는 JSON 32KiB 이하이며 character 길이 검증과 별개다. 공개 응답도 승인 데이터만 포함한다.

| API ID | Method | Endpoint | 설명 | 인증/CSRF | 서비스 ID | 공식 ID |
|---|---|---|---|---|---|---|
| API-01 | GET | `/api/accounts/csrf/` | CSRF 초기화 | 공개 | IR-AUTH-01 | F1202/F1208/NF1202 |
| API-02 | POST | `/api/accounts/signup/` | 회원가입 | 공개 + CSRF | IR-AUTH-01 | F1202/F1208/NF1202 |
| API-03 | POST | `/api/accounts/login/` | 세션 로그인 | 공개 + CSRF | IR-AUTH-01 | F1202/F1208/NF1202 |
| API-04 | POST | `/api/accounts/logout/` | 세션 로그아웃 | 회원 + CSRF | IR-AUTH-01 | F1202/F1208/NF1202 |
| API-05 | GET | `/api/accounts/me/` | 현재 사용자 | 회원 | IR-AUTH-01 | F1202/F1208/NF1202 |
| API-06 | GET | `/api/companies/` | 기업 검색 | 공개 | IR-COMP-01 | F1202/F1207/F1208 |
| API-07 | GET | `/api/companies/{id}/` | 기업 기본정보 | 공개 | IR-COMP-02 | F1204/F1207/F1208 |
| API-08 | GET | `/api/companies/{id}/reports/` | 기업 보고서 버전 목록 | 공개 | IR-COMP-02 | F1204/F1207/F1208 |
| API-09 | GET | `/api/companies/{id}/changes/` | 사업 변화 타임라인 | 공개 | IR-CHANGE-01 | F1205/F1207/F1209 |
| API-10 | GET | `/api/companies/{id}/cases/` | 기업 확장 사례 목록 | 공개 | IR-CHANGE-01 | F1205/F1207/F1209 |
| API-11 | GET | `/api/radar/cases/{id}/` | 사업 확장 사례 상세 | 공개 | IR-CHANGE-01 | F1205/F1207/F1209 |
| API-12 | GET | `/api/radar/evidence/{id}/` | 공시 원문 조각 조회 | 공개 | IR-EVID-01 | F1208 |
| API-13 | POST | `/api/benchmark/similar/` | 현재·과거 유사 기업 계산 | 회원 + CSRF | IR-REC-01 | F1209 |
| API-14 | POST | `/api/benchmark/recommendations/` | 신사업 검토 후보 계산 | 회원 + CSRF | IR-AI-01 | F1209/F1211 |
| API-15 | POST | `/api/radar/chat/` | 선택 범위 RAG 질문 | 회원 + CSRF | IR-RAG-01 | F1207/F1208/F1211/NF1202 |
| API-16 | GET | `/api/radar/posts/` | 게시글 목록 | 공개 | IR-COMM-01 | F1202/F1205/F1208/NF1202 |
| API-17 | POST | `/api/radar/posts/` | 게시글 작성 | 회원 + CSRF | IR-COMM-01 | F1202/F1205/F1208/NF1202 |
| API-18 | GET | `/api/radar/posts/{id}/` | 게시글 상세 | 공개 | IR-COMM-01 | F1202/F1205/F1208/NF1202 |
| API-19 | PATCH | `/api/radar/posts/{id}/` | 본인 게시글 수정 | 회원 + CSRF | IR-COMM-01 | F1202/F1205/F1208/NF1202 |
| API-20 | DELETE | `/api/radar/posts/{id}/` | 본인 게시글 비활성화 | 회원 + CSRF | IR-COMM-01 | F1202/F1205/F1208/NF1202 |
| API-21 | GET | `/api/radar/posts/{id}/comments/` | 댓글 목록 | 공개 | IR-COMM-02 | F1202/F1205/F1208/NF1202 |
| API-22 | POST | `/api/radar/posts/{id}/comments/` | 댓글 작성 | 회원 + CSRF | IR-COMM-02 | F1202/F1205/F1208/NF1202 |
| API-23 | PATCH | `/api/radar/comments/{id}/` | 본인 댓글 수정 | 회원 + CSRF | IR-COMM-02 | F1202/F1205/F1208/NF1202 |
| API-24 | DELETE | `/api/radar/comments/{id}/` | 본인 댓글 비활성화 | 회원 + CSRF | IR-COMM-02 | F1202/F1205/F1208/NF1202 |
| API-25 | GET | `/api/radar/comments/{id}/` | 댓글 상세 | 공개 | IR-COMM-02 | F1202/F1205/F1208/NF1202 |

### 커뮤니티 상세 계약

서비스 요구사항 IR-COMM-01/02, US-08, AC-08, 공식 F1202/F1205/F1208/NF1202. 작성자 서버 지정·읽기 공개·쓰기 회원·수정/삭제 작성자만. 관리자는 일반 작성자 endpoint를 우회하지 않고 별도 운영 숨김 명령 사용. 비활성 부모/글/댓글은 404다.

- 게시글 목록 query: q(0~100자, 부분 일치), search_by(선택·title 또는 body, 생략 시 제목/본문 모두 검색), mine(true이면 로그인 계정의 글만 조회·비로그인 시 401), company_id(선택·양의 ID), page/page_size. company_id가 유효 형식이지만 존재하지 않으면 404, 존재하나 글이 없으면 빈 results. Post는 -created_at,-id, Comment는 -created_at,-id 정렬(최신 댓글 우선). 페이지는 공통 1/20·최대 50이며 잘못된/범위 밖 페이지는 400(데이터 0일 때 1페이지는 정상 빈 목록).
- 생성 body: `{title,body,company_id?}`. title trim 1~200, body trim 1~10000. company_id는 생략/null 가능, 지정 시 실제 Company를 확인한다.
- 게시글 PATCH: title/body/company_id 중 하나 이상. 생략 필드는 유지, company_id=null로 연결 해제. author/is_active/시각 입력 금지.
- 댓글 목록 GET은 page/page_size만. 댓글 생성/PATCH body `{body}` trim 1~2000, post/author 입력 금지.
- 생성 201·조회/수정 200·DELETE 204(body 없음), 검증 400·익명 쓰기 401·CSRF/타인 403·비공개/미존재 404. DELETE는 is_active=false, 물리 삭제 아님. 알 수 없는 필드 거절.
- Post 응답 `{id,is_mine,company_id,title,body,created_at,updated_at}`. Comment 응답 `{id,post_id,is_mine,body,created_at,updated_at}`. 목록은 공통 페이지 외피. 작성자 계정 정보는 응답에서 제외하며, 작성자에게만 is_mine이 true다. 상세 요청 query/body 없음.

현재 커뮤니티 쓰기 요청과 좋아요 변경은 [JWT 인증 계약](AUTH_API.md)에 따라 `Authorization: Bearer <access>`를 사용한다. 조회는 공개다. 글 목록·상세 응답에는 view_count와 활성 댓글 수 comment_count를 포함한다. 글 상세 GET마다 1씩 증가하며 목록 조회와 수정 요청은 집계하지 않는다. 글 응답에는 연결 기업명 `company_name`(연결 없으면 null)을 포함하며, 글·댓글 응답에는 `liked`(현재 계정의 반응, 비회원은 false)와 `like_count`를 포함한다.

- 글 좋아요는 `PUT /api/radar/posts/{id}/like/`, 댓글 좋아요는 `PUT /api/radar/comments/{id}/like/`로 추가한다. 같은 경로에 `DELETE`를 보내 취소한다. 본문은 없고 성공 응답은 200 `{liked,like_count}`다. 동일 요청을 반복해도 사용자당 한 건만 반영된다. 비회원은 401, 비활성 대상이나 비활성 부모 글은 404다.
- `GET /api/radar/post-companies/?q=`는 게시글에 연결하거나 필터링할 기업을 찾아 `{results:[{id,name,stock_code}]}`를 반환한다. 기업명·종목코드로 검색하며 이름순 최대 30건이다.

### 기존 응답 보완

- Report.filed_at_precision은 date/datetime/unknown 저장값으로 서버 연결한다. 자정에서 정밀도를 추측하지 않는다.
- 추천 query.rcept_no를 필수 추가한다. 같은 선택 스냅샷의 실제 접수번호다.
- 각 추천에 explanation `{status:ready|unavailable,facts:[],inference:string|null,unknowns:[],evidence:Citation[]}`를 필수 추가한다. 실패 시 unavailable·빈 배열/null과 warning, 기본 계산 결과는 유지한다. AI가 후보/점수/순위를 만들거나 바꾸지 않는다. 금액/시간·근거 검증은 AI_DESIGN을 따른다.
- Citation은 기존 6개 필드를 유지하고 선택 start/end(항상 쌍), is_superseded를 추가한다. 모두 서버 계산이며 원문 offset 필요 시 evidence API로 조회한다. offset 없이 quote 인용 검사를 생략하지 않는다.
- 긴 evidence에서 start/end 생략은 첫 20000자 이내 조각이다. 다음 조각은 next_start를 사용한다. 정상 nonempty 블록에서 start<end·상한·원문 길이를 검증한다.
- 내부 data_pending은 공개 409 analysis_not_ready, 공급자 설정/한도/크레딧/일시 실패는 503 ai_unavailable로 매핑한다. timeout 504, 인용 차단 502는 유지한다.

타임라인·사례 상세는 현재 명시된 두 DTO를 보존한다. 공통 구조 통일/축약형의 의미는 E02 미정이므로 모델 구현 전에 합의한다. 모든 미정이 해결된 최종 serializer라고 보고하지 않는다.


2026-12-14: [Recommendation implementation, data review gates and validation](reviews/RECOMMENDATION_IMPLEMENTATION.md).

추천 관측의 `event_date`는 계획 일정을 실제 사건일로 표시하지 않는다. planned 단계는 null이며, 제공된 인용문으로 일정이 확인된 경우 별도 `planned_event_date`를 반환한다. 계획 일정은 실제 실행·양산·매출의 증거가 아니다. [연도 연결·시점 검증](reviews/RECOMMENDATION_QUALITY_REVIEW.md).

2026-12-15: `GET /api/companies/{id}/revenue-structures/` 추가. 선택 query는 `from_year`(2021), `to_year`(2025), `as_of`(오늘)이며 최대 10개년·미래 기준일 금지·승인/원문 검증·정정 유효 버전을 적용한다. 응답은 `{company_id,as_of,status,results,comparisons,warning}`. 금액·비중·증감률은 Decimal 문자열 또는 null이며 전체/부분 공개와 연결/별도·기간·분류를 보존한다. [매출 계약·외부 소스 확인 범위](DATA_SOURCE_EXTENSION.md)를 따른다. 입력 명령은 비공개 초안만 생성하며 공개 승인 API는 이번에 추가하지 않았다.

2026-12-15: `GET /api/companies/{id}/research-evidence/?as_of=YYYY-MM-DD` 추가. 기본은 오늘이며 미래 날짜·미등록 query는 400. `{company_id,as_of,patents,statistics,score_eligible:false,warning}`를 반환한다. 저장된 공개 참고 자료만 조회하며 외부 API 호출은 없다. 특허는 기업명 검색 CANDIDATE이며 공개일·수집일을 검사한다. 산업 통계는 표/항목/분류/단위가 일치한 시계열을 반환하고 비교 조건 미확인 시 전년비는 null이다. [기업분석 근거 연결 계약](COMPANY_EVIDENCE.md)을 따른다.

## 분석 대상 등록과 연간 사업 실적

- `GET /api/accounts/me/analysis-target/`는 로그인한 회원의 `{target}`을 반환한다. 미등록이면 `target`은 `null`이다. 등록된 응답은 기업 ID, 기업명, 종목코드, DART 고유번호, 업종코드를 포함한다.
- `PUT /api/accounts/me/analysis-target/`는 `{company_id}`로 기존 수집 기업을 저장한다. 기업이 없으면 `404`다. `DELETE`는 본인 선택을 해제하고 `204`를 반환한다. 응답은 `no-store`다.
- `GET /api/companies/{id}/financials/`는 공개 저장 자료를 조회한다. `year`, `period=annual`, `scope=CFS|OFS`, `as_of`가 선택 인자다. `scope`를 생략하면 해당 연도의 연결 자료를 우선하며 응답에 실제 범위를 표시한다. `financial_metrics`는 통화, 매출·전기 매출, 매출 증가율, 매출원가·원가율·전기 대비 차이와 공시 출처를 반환한다. 금액과 비율은 십진 문자열 또는 `null`이다.
- `history`는 선택 연도까지 최근 5개 사업연도 중 같은 회계 범위·통화로 확인한 매출을 반환한다. `operations`는 원문 셀과 단위를 대조한 R&D, 원재료, 생산·설비 항목이다. 보고서 기준일에 유효한 자료만 반환하며 화면 조회 시 OpenDART와 GMS를 호출하지 않는다.

## DART 기업 두 곳 직접 비교

`POST /api/benchmark/strategy/`는 로그인 회원이 고른 `company_id`, `peer_id`, 선택 `year`, `scope`, `as_of`, 필수 `external_ai_consent`를 검증한다. 공통 연도의 확인된 공시와 재무·운영·사례를 GMS에 보내 `new_business_opportunities`, `existing_business_improvements`, `missing_data`, 서버 출처 목록 `sources`를 반환한다. 각각의 제안은 제공된 source_id와 정확 인용을 포함한다. 결과는 회원별 AI 실행 기록에 저장하며 동일 근거·모델 재요청은 완료 캐시를 반환한다. 두 기업 자료가 부족하면 409, 출처 검증 실패는 502, 공급자 오류는 503, 시간 초과는 504다.

매그나칩반도체처럼 사업보고서 대신 별도 감사보고서를 제출하는 기업은 `AUDIT` 보고서 유형을 사용한다. 일반기업회계기준 감사보고서와 다른 재무 작성 기준의 공시는 단순 차이 계산을 보류하고 각각의 금액·출처를 표시한다. `collect_audit_reports --corp-code 01442090`은 엄격 XML 및 기간·단위·계정 열을 확인한다. 2021년 원문은 보존했으며 현재 구조 검증에서 반영이 보류되었다.

- `GET /api/companies/compare/?company_id=…&peer_id=…&year=…&scope=CFS&as_of=YYYY-MM-DD`는 명시적으로 고른 서로 다른 기업 두 곳의 저장된 공개 근거를 반환한다. `company_id`, `peer_id`는 필수다. 등록해 둔 분석 대상은 브라우저가 기본값으로 불러온다. 비교 API는 회원 설정을 변경하지 않는다.
- 조건을 생략하면 가장 최근 공통 사업연도와 공통 회계 범위를 선택한다. 공통 범위에서 연결을 우선한다. 같은 회계 기간·범위·통화가 확인된 재무 지표만 내 기업에서 비교 기업 값을 빼서 차이를 반환한다. 같은 기업이나 미래 기준일은 `400`, 원장에 없는 기업은 `404`다.
- 응답은 `company`, `peer`, `fiscal_year`, `available_years`, `shared_years`, `scope`, `available_scopes`, `industry_status`, `business_similarity`, `financial_comparison`을 포함한다. 각 기업의 `report`, `overview`, `financial_metrics`, `operations`, `revenue_structures`, `coverage`, `changes`에서 자료와 출처를 확인한다. 비교 시 선택한 범위에 승인 사례가 있으면 기존 사례 채팅으로 질문할 수 있다.
- 기업 검색은 저장된 DART 기업 원장을 읽는다. 원장에만 존재하는 회사도 선택할 수 있으며, 공시나 검토 데이터가 없을 경우 응답에서 그 상태를 구분한다. 공식 원장은 `python backend/manage.py collect_company_catalog --download --apply`로 가져온다. 존재하는 기업의 기본정보와 공시 자료는 유지한다.
