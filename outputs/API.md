# API 명세

기획·설계 단계의 API 계약이며 실제 구현 응답은 아니다. 총 25개 API를 정의한다. `?`는 선택 필드다.

목록은 `{count, next, previous, results}` 형식이며 page_size는 기본 20, 최대 50이다. 쓰기 요청은 CSRF를 검사하고 게시글·댓글 수정/삭제는 작성자만 가능하다.

오류는 `{error: {code, message, fields, request_id}}`로 반환한다. 400 입력 오류, 401 인증 필요, 403 권한·CSRF, 404 미존재, 409 분석 미준비, 429 호출 제한, 502 인용 검증 실패, 503 AI 이용 불가, 504 시간 초과를 구분한다.

RAG는 기업·사업연도 1~3개·선택 사례 범위를 사용하며 근거가 없으면 unknown=true로 안내한다. 추천은 승인된 사실과 실제 사례를 바탕으로 계산하고 AI 설명이 후보나 순위를 바꾸지 않는다.

### API-01 CSRF 초기화

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/accounts/csrf/` |
| 설명 | CSRF 초기화 |
| Request | 없음 |
| Response | 200: {csrf_token} |
| 인증 필요 여부 | 공개 |

### API-02 회원가입

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/accounts/signup/` |
| 설명 | 회원가입 |
| Request | JSON {username, password, password_confirm, email?} |
| Response | 201: {user} |
| 인증 필요 여부 | 공개 + CSRF |

### API-03 세션 로그인

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/accounts/login/` |
| 설명 | 세션 로그인 |
| Request | JSON {username, password} |
| Response | 200: {user, csrf_token} |
| 인증 필요 여부 | 공개 + CSRF |

### API-04 세션 로그아웃

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/accounts/logout/` |
| 설명 | 세션 로그아웃 |
| Request | JSON object |
| Response | 200: {detail} |
| 인증 필요 여부 | 회원 + CSRF |

### API-05 현재 사용자

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/accounts/me/` |
| 설명 | 현재 사용자 |
| Request | 없음 |
| Response | 200: {user} |
| 인증 필요 여부 | 회원 |

### API-06 기업 검색

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/companies/` |
| 설명 | 기업 검색 |
| Request | query: q (선택) / query: supported_only (선택) / query: page (선택) / query: page_size (선택) |
| Response | 200: {count, next, previous, results} |
| 인증 필요 여부 | 공개 |

### API-07 기업 기본정보

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/companies/{id}/` |
| 설명 | 기업 기본정보 |
| Request | path: id (필수) |
| Response | 200: {id, corp_code, name, stock_code, industry_code, is_supported, analysis_status, available_years, profile, profile_fetched_at} |
| 인증 필요 여부 | 공개 |

### API-08 기업 보고서 버전 목록

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/companies/{id}/reports/` |
| 설명 | 기업 보고서 버전 목록 |
| Request | path: id (필수) / query: year (선택) / query: as_of (선택) / query: include_versions (선택) / query: page (선택) / query: page_size (선택) |
| Response | 200: {count, next, previous, results} |
| 인증 필요 여부 | 공개 |

### API-09 사업 변화 타임라인

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/companies/{id}/changes/` |
| 설명 | 사업 변화 타임라인 |
| Request | path: id (필수) / query: from_year (선택) / query: to_year (선택) / query: as_of (선택) / query: case_id (선택) / query: page (선택) / query: page_size (선택) |
| Response | 200: {count, next, previous, results} |
| 인증 필요 여부 | 공개 |

### API-10 기업 확장 사례 목록

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/companies/{id}/cases/` |
| 설명 | 기업 확장 사례 목록 |
| Request | path: id (필수) / query: as_of (선택) / query: stage (선택) / query: page (선택) / query: page_size (선택) |
| Response | 200: {count, next, previous, results} |
| 인증 필요 여부 | 공개 |

### API-11 사업 확장 사례 상세

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/radar/cases/{id}/` |
| 설명 | 사업 확장 사례 상세 |
| Request | path: id (필수) / query: as_of (선택) |
| Response | 200: {id, company_id, case_key, title, first_observed_fiscal_year, first_event_date, company_name, existing_business, expansion_business, subject, observations} |
| 인증 필요 여부 | 공개 |

### API-12 공시 원문 조각 조회

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/radar/evidence/{id}/` |
| 설명 | 공시 원문 조각 조회 |
| Request | path: id (필수) / query: start (선택) / query: end (선택) |
| Response | 200: {source_block_id, company_id, company_name, fiscal_year, rcept_no, section_path, kind, text, start, end, total_length, next_start, is_superseded, source_url} |
| 인증 필요 여부 | 공개 |

### API-13 현재·과거 유사 기업 계산

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/benchmark/similar/` |
| 설명 | 현재·과거 유사 기업 계산 |
| Request | JSON {company_id, mode, reference_year?, as_of?, limit?} |
| Response | 200: {query, algorithm_version, embedding_model, dimensions, eligible_company_count, results, excluded, warnings} |
| 인증 필요 여부 | 회원 + CSRF |

### API-14 신사업 검토 후보 계산

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/benchmark/recommendations/` |
| 설명 | 신사업 검토 후보 계산 |
| Request | JSON {company_id, mode?, reference_year?, as_of?, limit?} |
| Response | 200: {query, algorithm_version, results, excluded_existing_business_count, warnings} |
| 인증 필요 여부 | 회원 + CSRF |

### API-15 선택 범위 RAG 질문

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/radar/chat/` |
| 설명 | 선택 범위 RAG 질문 |
| Request | JSON {company_id, years, case_id?, question, as_of?} |
| Response | 200: {answer, unknown, scope, citations, retrieval, request_id} |
| 인증 필요 여부 | 회원 + CSRF |

### API-16 게시글 목록

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/radar/posts/` |
| 설명 | 게시글 목록 |
| Request | query: page (선택) / query: page_size (선택) / query: q (선택) / query: company_id (선택) |
| Response | 200: {count, next, previous, results} |
| 인증 필요 여부 | 공개 |

### API-17 게시글 작성

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/radar/posts/` |
| 설명 | 게시글 작성 |
| Request | JSON {company_id?, title, body} |
| Response | 201: {id, author, company_id, title, body, created_at, updated_at} |
| 인증 필요 여부 | 회원 + CSRF |

### API-18 게시글 상세

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/radar/posts/{id}/` |
| 설명 | 게시글 상세 |
| Request | path: id (필수) |
| Response | 200: {id, author, company_id, title, body, created_at, updated_at} |
| 인증 필요 여부 | 공개 |

### API-19 본인 게시글 수정

| 항목 | 내용 |
|---|---|
| Method | PATCH |
| Endpoint | `/api/radar/posts/{id}/` |
| 설명 | 본인 게시글 수정 |
| Request | path: id (필수) / JSON {company_id?, title?, body?} |
| Response | 200: {id, author, company_id, title, body, created_at, updated_at} |
| 인증 필요 여부 | 회원 + CSRF |

### API-20 본인 게시글 비활성화

| 항목 | 내용 |
|---|---|
| Method | DELETE |
| Endpoint | `/api/radar/posts/{id}/` |
| 설명 | 본인 게시글 비활성화 |
| Request | path: id (필수) |
| Response | 204: 본문 없음 |
| 인증 필요 여부 | 회원 + CSRF |

### API-21 댓글 목록

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/radar/posts/{id}/comments/` |
| 설명 | 댓글 목록 |
| Request | path: id (필수) / query: page (선택) / query: page_size (선택) |
| Response | 200: {count, next, previous, results} |
| 인증 필요 여부 | 공개 |

### API-22 댓글 작성

| 항목 | 내용 |
|---|---|
| Method | POST |
| Endpoint | `/api/radar/posts/{id}/comments/` |
| 설명 | 댓글 작성 |
| Request | path: id (필수) / JSON {body} |
| Response | 201: {id, post_id, author, body, created_at, updated_at} |
| 인증 필요 여부 | 회원 + CSRF |

### API-23 본인 댓글 수정

| 항목 | 내용 |
|---|---|
| Method | PATCH |
| Endpoint | `/api/radar/comments/{id}/` |
| 설명 | 본인 댓글 수정 |
| Request | path: id (필수) / JSON {body} |
| Response | 200: {id, post_id, author, body, created_at, updated_at} |
| 인증 필요 여부 | 회원 + CSRF |

### API-24 본인 댓글 비활성화

| 항목 | 내용 |
|---|---|
| Method | DELETE |
| Endpoint | `/api/radar/comments/{id}/` |
| 설명 | 본인 댓글 비활성화 |
| Request | path: id (필수) |
| Response | 204: 본문 없음 |
| 인증 필요 여부 | 회원 + CSRF |

### API-25 댓글 상세

| 항목 | 내용 |
|---|---|
| Method | GET |
| Endpoint | `/api/radar/comments/{id}/` |
| 설명 | 댓글 상세 |
| Request | path: id (필수) |
| Response | 200: {id, post_id, author, body, created_at, updated_at} |
| 인증 필요 여부 | 공개 |
