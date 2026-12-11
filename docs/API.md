# MVP API 계약 v2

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

- 게시글 목록 query: q(0~100자, 제목/본문 부분 일치), company_id(선택·양의 ID), page/page_size. company_id가 유효 형식이지만 존재하지 않으면 404, 존재하나 글이 없으면 빈 results. Post는 -created_at,-id, Comment는 created_at,id 정렬. 페이지는 공통 1/20·최대 50이며 잘못된/범위 밖 페이지는 400(데이터 0일 때 1페이지는 정상 빈 목록).
- 생성 body: `{title,body,company_id?}`. title trim 1~200, body trim 1~10000. company_id는 생략/null 가능, 지정 시 실제 Company를 확인한다.
- 게시글 PATCH: title/body/company_id 중 하나 이상. 생략 필드는 유지, company_id=null로 연결 해제. author/is_active/시각 입력 금지.
- 댓글 목록 GET은 page/page_size만. 댓글 생성/PATCH body `{body}` trim 1~2000, post/author 입력 금지.
- 생성 201·조회/수정 200·DELETE 204(body 없음), 검증 400·익명 쓰기 401·CSRF/타인 403·비공개/미존재 404. DELETE는 is_active=false, 물리 삭제 아님. 알 수 없는 필드 거절.
- Post 응답 `{id,author:{id,username},company_id,title,body,created_at,updated_at}`. Comment 응답 `{id,post_id,author:{id,username},body,created_at,updated_at}`. 목록은 공통 페이지 외피. email·암호·비활성 상태는 노출하지 않는다. 상세 요청 query/body 없음.

### 기존 응답 보완

- Report.filed_at_precision은 date/datetime/unknown 저장값으로 서버 연결한다. 자정에서 정밀도를 추측하지 않는다.
- 추천 query.rcept_no를 필수 추가한다. 같은 선택 스냅샷의 실제 접수번호다.
- 각 추천에 explanation `{status:ready|unavailable,facts:[],inference:string|null,unknowns:[],evidence:Citation[]}`를 필수 추가한다. 실패 시 unavailable·빈 배열/null과 warning, 기본 계산 결과는 유지한다. AI가 후보/점수/순위를 만들거나 바꾸지 않는다. 금액/시간·근거 검증은 AI_DESIGN을 따른다.
- Citation은 기존 6개 필드를 유지하고 선택 start/end(항상 쌍), is_superseded를 추가한다. 모두 서버 계산이며 원문 offset 필요 시 evidence API로 조회한다. offset 없이 quote 인용 검사를 생략하지 않는다.
- 긴 evidence에서 start/end 생략은 첫 20000자 이내 조각이다. 다음 조각은 next_start를 사용한다. 정상 nonempty 블록에서 start<end·상한·원문 길이를 검증한다.
- 내부 data_pending은 공개 409 analysis_not_ready, 공급자 설정/한도/크레딧/일시 실패는 503 ai_unavailable로 매핑한다. timeout 504, 인용 차단 502는 유지한다.

타임라인·사례 상세는 현재 명시된 두 DTO를 보존한다. 공통 구조 통일/축약형의 의미는 E02 미정이므로 모델 구현 전에 합의한다. 모든 미정이 해결된 최종 serializer라고 보고하지 않는다.
