# 서비스 API 계약

2026-12-22 개발 브랜치 기준. 전체 경로와 요청·응답 스키마는 [OpenAPI](openapi.yaml)를 참고한다. 경로의 숫자 ID는 DB 기본 키다. DART 고유번호와 종목코드는 검색 값으로 사용한다. 프런트는 같은 origin의 상대 경로 `/api/`를 사용하며 경로 끝의 슬래시를 유지한다.

## 인증과 회원 설정

| 메서드·경로 | 접근 | 계약 |
|---|---|---|
| GET `/api/accounts/csrf/` | 공개 | CSRF 쿠키와 `csrf_token` 반환 |
| GET `/api/accounts/session-status/` | 공개 | `has_refresh_cookie` 반환. 비회원 진입 시 CSRF 쿠키를 만들지 않음 |
| GET `/api/accounts/policies/` | 공개 | 약관·개인정보·쿠키 문서, 버전과 해시 |
| POST `/api/accounts/signup/` | CSRF | `login_id`, `email`, `password`, `password_confirm`와 최신 문서 동의. 201 `{user}`. 닉네임은 서버에서 생성 |
| POST `/api/accounts/login/` | CSRF | `login_id`, `password` → `{access, user, csrf_token}`와 Refresh 쿠키 |
| POST `/api/accounts/token/refresh/` | CSRF + Refresh 쿠키 | 빈 객체 → `{access}`와 회전한 Refresh 쿠키 |
| POST `/api/accounts/logout/` | CSRF | 빈 객체. 현재 브라우저의 Refresh 쿠키를 정리하고 204 반환 |
| GET, PATCH `/api/accounts/me/` | 회원 | 본인 조회, `{nickname}`으로 닉네임 1회 변경 |
| GET, PUT `/api/accounts/me/company/` | 회원 | 직접 입력 회사와 산업 선택지 조회, 회사 프로필 전체 교체. 최초 저장 201, 수정 200 |
| GET, PUT, DELETE `/api/accounts/me/analysis-target/` | 회원 | 비교용 DART 기업 조회·선택·해제. PUT은 `{company_id}`. 미선택 시 `{target: null}` |
| GET, POST, DELETE `/api/accounts/me/consents/` | 회원, POST·DELETE는 CSRF 추가 | 동의 이력 조회, 최신 동의 저장, 동의 철회. 철회하면 현재 브라우저 로그인이 종료됨 |
| GET `/api/accounts/social/providers/` | 공개 | Google·Kakao 활성 여부 |
| POST `/api/accounts/social/{provider}/start/` | CSRF | 신규 가입은 최신 문서 동의, 기존 계정은 `login_only: true`. 제공자 인증 URL 반환 |
| GET `/api/accounts/{provider}/callback/` | 소셜 로그인 흐름 | 제공자 응답 처리 후 서비스 경로로 302 이동 |

회원 API는 `Authorization: Bearer <access>`를 사용한다. Access는 10분, HttpOnly Refresh 쿠키는 7일이며 갱신 시 회전한다. CSRF가 필요한 요청은 쿠키와 `X-CSRFToken`을 함께 보낸다. 동의가 없는 회원에게는 일반 회원 API가 403 `consent_required`를 반환한다. 재동의에 필요한 계정 조회와 동의 API는 접근 가능하다. 가입 동의와 AI 실행별 외부 전송 동의는 별도로 받는다. [인증](AUTH_API.md) · [개인정보 동의](PRIVACY_CONSENT.md) · [소셜 로그인](SOCIAL_LOGIN_SETUP.md)

## 공개 기업 탐색과 비교

| 메서드·경로 | 계약 |
|---|---|
| GET `/api/companies/` | 빈 검색어로 전체 원장 탐색, 기업명·초성·코드 검색. `supported_only`, `has_reports`, `industry`, `industry_group`, `year`, `ordering`, 페이지 조건. 응답에 `filters` 포함 |
| GET `/api/companies/suggestions/` | `q` 자동완성 후보 최대 6건 |
| GET `/api/companies/{id}/` | 기업 정보, 수집·분석 가능 연도, 공개 기업 개황 |
| GET `/api/companies/{id}/reports/` | 선택 기업의 공개 보고서 메타데이터·사업개요 발췌. `year`, `as_of`, `include_versions`, 페이지 조건 |
| GET `/api/companies/{id}/financials/` | 연간 사업 실적, 검증된 재무 수치·지표 및 출처. 회계 범위와 기간 비교 상태 포함 |
| GET `/api/companies/{id}/revenue-structures/` | 검토한 사업부문별 매출 구조·기간 비교·출처 |
| GET `/api/companies/{id}/research-evidence/` | 수집된 기업 특허 후보·전국 산업 참고 지표 |
| GET `/api/companies/compare/` | `company_id`, `peer_id`, 선택 `year`, `scope`, `as_of`. 두 기업의 공시·재무·사업 근거와 비교 버전 반환 |

2026-12-23 기업 탐색: 검색어가 없으면 `ordering=reports_first`가 기본이며 현재 유효·비철회 보고서 보유 → 종목코드 보유 → 종목코드·기업명·고유번호 순으로 표시한다. `ordering=name`은 명시적 기업명순이고, 검색어가 있으면 기존 검색 일치 순위를 유지한다. `industry_group=30`은 DART 코드의 지원되는 2자리 상위 분류로 찾고 `unknown`은 미확인 코드를 포함한다. 원문 코드·기존 팀 분류는 수정하지 않는다.

기업 응답에 `industry_group`, `industry_name`을 추가했다. `filters.industry_groups`는 `value/label/count/report_count`, `filters.summary`는 `total_companies/report_companies`를 반환한다. 이 집계는 검색 조건과 무관한 전체 저장 원장 기준이며 페이지의 `count`와 구분한다. 기존 `filters.industries`, `filters.years`는 유지한다. 상세 설계와 수집 기록은 [기업 탐색 개선](COMPANY_DISCOVERY.md)을 참고한다.

비교는 같은 사업연도와 유효한 재무 작성 기준을 확인한다. 회계기준·통화·기간 비교 조건이 맞지 않으면 차이 계산을 보류한다. 사업 유사도는 호환되는 승인 벡터가 있을 때 계산하며, 수치가 부족하면 화면에 자료 부족 상태를 표시한다. 사업보고서 대신 감사보고서가 있는 기업도 수집 데이터에 따라 비교할 수 있다.

## 회원 회사 정보 기반 AI API 설계

2026-12-23 연구개발비 연결: RAG가 검증된 `ReportOperatingFact`를 `source_kind=operating`으로 검색한다. 인용은 `source_id=operating:<id>`, `source_block_id=null`, `metric_label`, `metric_scope`, 실제 공시 URL을 포함한다. 연구개발비 질문은 해당 지표를 우선하고 양쪽 근거가 있을 때 비교 예시를 제공한다. `comparison_notes`는 공시 지표명·산정 범위 차이에 따른 서버 안내다. 매그나칩의 경상연구개발비(별도)와 SK하이닉스의 연구개발비용 합계(연결)를 같은 지표로 간주하지 않으며, 정책 안내를 공시 원문 인용에 섞지 않는다.

2026-12-23 두 기업 RAG: 기업 비교 화면은 `company_id`(우리 기업/비교 기준), `peer_id`(분석 대상)를 함께 보낸다. 기업 상세에서 `peer_id`를 생략하면 서버가 로그인 회원의 `AccountProfile.analysis_company`를 조회하여 등록 기업을 왼쪽, 상세 기업을 오른쪽으로 연결한다. 등록 기업이 없거나 같은 기업이면 단일 검색을 유지하고 GET의 `comparison: false`, `scope_notice`로 안내한다. 직접 입력 회사 소개는 공시 근거로 사용하지 않는다.

GET은 `comparison`, `peer`, `scope_notice`, 양쪽 수집 연도의 합집합인 `company.years`를 추가로 반환한다. `years`를 지정한 예시 질문은 양쪽에 필요한 근거가 있을 때만 표시한다. POST는 양쪽에 동일한 `years`, `as_of`를 적용해 기업별 최대 5개씩 총 10개를 검색한다. 응답 인용에는 `company_id`, `company_name`, 비교 시 `company_role`을 보강한다. `comparison_status`는 `both_grounded`(양쪽 인용 존재), `partial`(한쪽만 인용), `unavailable`(직접 답할 인용 없음)이며 `missing_data`에 부족한 기업을 명시한다. `both_grounded`가 수치의 직접 비교 가능성이나 의미적 정확성 보장을 뜻하지는 않는다. 서로 다른 연도·연결/별도·통화·기간을 임의로 맞추지 않으며, 채팅에서 양쪽 수치를 새로 빼거나 배수를 계산하지 않는다. 차이 계산은 기존 정형 기업 비교 API에서 조건을 검증한 결과를 사용한다.

2026-12-23 예시 질문: `GET /api/radar/company-chat/`에 `company_id`, 선택 `years=2024,2025`와 `as_of=2026-12-23`을 보내면 `suggested_questions`를 함께 반환한다. 선택 범위의 실제 검색 근거를 검사하며 AI 호출은 없다. 검증 재무에 매출액·증가율이 있을 때만 해당 질문을, 검색된 사업개요 문단이 있을 때만 사업 질문을 표시한다. 자료가 없거나 범위를 지정하지 않으면 빈 배열이다. 기본 연구개발비·양산 질문은 제거했고 자유 질문 입력은 유지한다. 예시가 있다는 사실은 생성 답변의 의미 정확성을 보장하지 않는다.

| 메서드·경로 | 계약 |
|---|---|
| GET, POST `/api/benchmark/me/analysis/` | 직접 입력한 내 회사의 최근 분석 조회·실행. POST는 `expected_profile_hash`와 `external_ai_consent: true` 필요 |
| GET, POST `/api/benchmark/me/recommendations/` | 내 회사 사업과 유사했던 과거 기업 및 이후 승인 확장 사례 조회·계산. 선택 AI 설명은 별도 동의 필요 |
| POST `/api/benchmark/strategy/` | 사용자가 선택한 DART 기업 두 곳의 공개 공시·재무를 바탕으로 검토할 전략 생성. 명시적 전송 동의 필요 |
| GET, POST `/api/benchmark/me/reports/` | 저장한 비교 보고서 목록과 새 보고서 저장. POST에는 비교 조건, `comparison_version`, 본인의 `strategy_id`가 필요 |
| GET `/api/benchmark/me/reports/{id}/` | 본인에게 저장된 비교·전략 스냅샷 열기 |

직접 입력 분석과 DART 기업 비교는 서로 다른 입력을 사용한다. 비교 데이터나 전략의 버전이 맞지 않으면 저장은 409를 반환한다. 같은 버전 저장은 기존 보고서를 반환한다. 추천·AI 처리의 검증과 실패 정책은 [AI 계약](AI.md)을 따른다.

전략 호출이 실패하면 응답의 `attempt`에 본인 실행의 `event_id`, `status`, `last_error_code`, `retry_allowed`를 제공한다. 확정 실패이고 `retry_allowed: true`인 경우에만 같은 비교 조건과 최신 `retry_event_id`를 보내 명시적으로 재실행할 수 있다. 재실행은 별도 호출로 사용량에 포함되며 이전 실패 기록은 유지한다. 진행 중·타임아웃 등 완료 여부가 불명확한 요청은 409로 차단하고, 완료 결과는 캐시를 재사용한다. 일반 오류에는 `attempt`가 없을 수 있다.

## 공시와 사례에 질문하기

| 메서드·경로 | 회원 계약 |
|---|---|
| GET, POST `/api/radar/company-chat/` | `company_id`, 선택 `peer_id`. 두 기업 공시·재무 검색, 기업별 인용과 근거 부족 상태 반환. 등록 기업 자동 연결 지원 |
| GET, POST `/api/radar/chat/` | GET은 이용 가능한 승인 사례 조회. POST는 지정한 `case_id`의 승인 공시 발췌를 검색 |

POST는 공통으로 `company_id`, `years`, `question`, `external_ai_consent: true`를 받는다. 기준일 `as_of`는 생략 시 오늘(KST)이다. 이어지는 질문은 `previous_questions`를 최대 3개 보낼 수 있다. 검색 결과에 답변할 근거가 부족하면 `unknown`을 반환한다. 응답의 `claims`와 `citations`로 답변과 근거를 연결한다. [RAG 구현](RAG_IMPLEMENTATION.md)

## 커뮤니티

| 메서드·경로 | 계약 |
|---|---|
| GET, POST `/api/radar/posts/` | 공개 목록·검색과 회원 작성. `mine=true`는 회원 전용. 글 작성은 제목·본문과 선택 기업 ID를 받음 |
| GET `/api/radar/post-companies/` | 글에 연결할 공개 기업 검색. 기업명·종목코드로 최대 30건 반환 |
| GET, PATCH, DELETE `/api/radar/posts/{id}/` | 공개 상세, 작성자 수정·삭제. 상세 GET은 조회 수 증가 |
| GET, POST `/api/radar/posts/{id}/comments/` | 공개 댓글 목록과 회원 댓글 작성 |
| GET, PATCH, DELETE `/api/radar/comments/{id}/` | 공개 댓글 조회와 작성자 수정·삭제 |
| PUT, DELETE `/api/radar/posts/{id}/like/` | 회원 글 좋아요·해제 |
| PUT, DELETE `/api/radar/comments/{id}/like/` | 회원 댓글 좋아요·해제 |
| PUT, DELETE `/api/radar/posts/{id}/scrap/` | 회원 글 스크랩·해제 |
| GET `/api/radar/me/scraps/` | 내 활성 게시글 스크랩 목록 |

글/댓글의 수정·삭제 권한은 서버에서 확인한다. 삭제는 비활성화로 처리한다. 글은 `view_count`, `comment_count`, `liked`, `like_count`, `scrapped`로 화면 상태를 제공한다. 목록의 회원 상태는 유효한 Access를 함께 보낼 때 개인화된다.

## 공통 응답 및 화면 처리

- 목록 엔드포인트의 페이지 응답은 `count`, `next`, `previous`, `results`를 사용한다. 조건 조회가 실패하면 기존 데이터가 없는 상태와 서버 오류를 화면에서 구분한다.
- 오류 외피는 `{error: {code, message, fields}}`다. 401은 인증, 403은 권한·동의·CSRF, 409는 버전 불일치 또는 처리 상태, 429는 제한 도달을 나타낼 수 있으므로 코드도 확인한다.
- 초기 설계 API ID는 요구사항과 초기 제출물의 추적에 사용한다. 현재 호출 가능한 경로는 이 문서와 [OpenAPI](openapi.yaml)를 기준으로 확인한다.
