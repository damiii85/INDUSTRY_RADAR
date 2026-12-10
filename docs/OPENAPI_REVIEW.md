> 2026-12-10 v2 갱신: 아래 2026-12-08 기록은 당시 검토 이력이다. 현재 API는 기존 15개+커뮤니티 10개=25개 operation/19개 path이며 현재 변경·미정 상태는 문서 끝 v2 표가 우선한다. 과거 외부 Swagger 검증은 v2 검증 결과가 아니다.

# OpenAPI 명세 및 설계 정합성 검토

2026-12-08 기준, 팀 최종 승인 전 검토 결과다. [openapi.yaml](openapi.yaml)은 [API.md](API.md)의 15개 API를 Swagger Editor에서 검토하기 위한 OpenAPI 3.0.3 명세다. API·모델·마이그레이션을 구현하거나 기존 설계를 확정한 결과가 아니다.

## 1. 산출물과 기준

이번에 `docs/openapi.yaml`과 이 문서를 생성했다. 기존 `README.md`, `gkw_README.md`, `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ERD.md`, `docs/ERD.dbml`, `docs/API.md`, `docs/DATA_PIPELINE.md`, `docs/RECOMMENDATION.md`, `docs/RAG.md`, `docs/DEVELOPMENT_PLAN.md`를 확인했다. 기존 문서와 DBML은 수정하지 않았다.

| 태그 | 개수 | 책임 |
|---|---:|---|
| accounts | 5 | CSRF, 가입, 로그인, 로그아웃, 현재 사용자 |
| companies | 2 | 기업 검색, 기본정보 |
| industry_radar | 6 | 기업 보고서·타임라인·사례 목록, 사례 상세, 원문 근거, RAG |
| benchmark | 2 | 기업 유사도, 신사업 검토 후보 |
| 합계 | 15 | 15개 경로, GET 9개 / POST 6개 |

공통 구조는 `components/schemas` 50개로 분리했다. 파라미터·쿠키 응답 헤더·오류 응답·세션 인증 정의도 재사용한다. 기업 하위 URL의 분석 API는 기존 앱 책임에 따라 `industry_radar` 태그에 넣었다.

명세에서 보존한 원칙은 다음과 같다.

- URL은 `/api/` 및 trailing slash를 유지한다. 운영자 수집·승인 API, 대화 이력, 추천 저장 API는 추가하지 않았다.
- 모든 POST에 필수 `X-CSRFToken` 헤더와 대응 CSRF cookie 전송 정책을 설명한다. 세션이 필요한 5개 API는 cookie 기반 `sessionAuth`를 명시한다. CSRF는 로그인 인증 방식으로 취급하지 않는다.
- 페이지 기본값은 `page=1`, `page_size=20`, 최대 50이다. `next`/`previous`는 상대 URL 또는 null이다.
- JSON body 최대 32KiB, 동적인 현재 KST 날짜 기본값, 미래 `as_of` 거절, 필드 간 조건은 설명 및 `x-*` 확장으로 기록한다. 일반 OpenAPI 검증만으로 이 조건들이 서버에서 강제되는 것은 아니다.
- RAG 요청 years는 **중복 제거 후** 1~3개다. 원시 배열을 `maxItems=3`, `uniqueItems=true`로 제한하면 기존 정규화 계약을 바꾸므로, 요청에서는 이를 강제하지 않고 설명한다. 응답 scope의 정규화 배열에는 두 제약을 표시했다.
- 미확정 enum·문자열 길이·집계 규칙은 `x-design-review`와 설명으로 남겼다. 회사 `analysis_status`에 보고서 `analysis_state` enum을 임의로 복사하지 않았다.
- API.md가 응답 필수/선택을 전부 열거하지 않아, 각 응답 예시에 실제로 나오는 필드를 해당 응답의 필수 구조로 옮겼다. 조건부 `subsequent_event`, 선택 `error.fields`, 선택 `scope.case_id`는 설명을 붙였다. 이는 최종 serializer 승인 대상이다.
- 사례 상세와 타임라인의 예시가 달라 임시로 별도 관찰 스키마를 두었다. 같은 계약으로 확정했다는 뜻이 아니다. 아래 E02를 먼저 해결해야 한다.
- 공개하지 않는 원문 경로, 비밀번호 해시, 검토 이력, 벡터는 응답 스키마에 추가하지 않았다. 클라이언트의 문서·벡터·URL 입력도 허용하지 않는다.

## 2. 분류 1 — 개발 착수 전에 반드시 확정할 사항

아래 표는 원래 문서가 결정하지 않은 항목이다. 명백한 문서 간 불일치는 분류 4에 별도로 기록했다. 분류 4의 개발 전 해결 대상도 함께 합의해야 한다.

| ID | 미정 사항과 원인 | 영향 | 권장 해결 방법 |
|---|---|---|---|
| D01 | ERD의 report_type/report_name/raw_path/source_url, 각 버전명, event_key/product_label/title/review_status 등 Char·URL 최대 길이가 없음 | Django CharField 선언·검증·DDL을 일관되게 만들 수 없음. DBML의 길이 없는 varchar를 최종 DB 타입으로 오해할 수 있음 | 실제 원문/버전명 표본과 키 생성 규칙을 보고 필드별 길이·빈 문자열 허용·초과 처리 정책을 ERD에 확정. 그 뒤 DBML과 공개 API의 관련 maxLength를 함께 반영. source_url 길이를 URLField 기본값으로 몰래 확정하지 않음 |
| D02 | Snapshot 상태는 5개가 명시됐지만 BusinessCase/CaseObservation의 review_status 전체 집합과 전이 규칙은 없음 | review_required 후보 저장, 승인/재승인, 공개 필터, seed가 담당자마다 달라질 수 있음 | 공통 상태를 공유할지 별도로 둘지 결정. pending→기계 검사→사람 승인 및 철회/재검토 시 is_active 처리를 표로 확정. 두 모델에 Snapshot enum을 자동 복사하지 않음 |
| D03 | nullable reviewed_by FK의 삭제 정책 미정 | 사용자 비활성화/삭제 시 승인 감사 이력 처리 차이 | 기존 비활성화 원칙을 우선하고 PROTECT 또는 SET_NULL 중 필요한 정책을 합의. Django on_delete와 SQL 참조 동작은 구분 |
| D04 | Company의 analysis_status/available_years와 사례 latest_stage/revenue_confirmed의 집계 규칙 미정 | 여러 연도 중 일부 실패·정정 처리 중·승인/벡터 미완료인 기업을 ready로 잘못 표시할 수 있음 | 연도/공시별 준비 조건, 지원 가능 연도, 요청 cutoff에서의 사례 집계 규칙을 명시. 기업 원장에 집계 컬럼을 즉시 추가할 필요는 없음 |
| D05 | 부분 날짜의 표시 의미는 있으나 ERD §4 인덱스의 date가 실제 컬럼명/식이 아님. DBML은 event_date jsonb로 대응 표시 | JSONB 전체 B-tree 순서는 사건 날짜 구간의 시간순 정렬을 보장하지 않음. SQL/Python에서 다른 정렬이 생길 수 있음 | `{value,precision}`는 유지. 구간 시작/끝 계산, unknown fallback, tie-breaker를 먼저 합의. 인덱스는 아래 E03처럼 별도 검토하며 정렬용 날짜를 실제 사건일로 표시하지 않음 |
| D06 | 응답 예시가 필수 필드 계약을 대신하고 선택값의 null/생략 기준이 완전하지 않음 | 타입 생성 및 Vue 빈 상태 처리가 달라짐 | 현재 명세의 required 목록, `error.fields`, `scope.case_id`, 사례 집계값 null 처리, 공개 evidence 필드를 팀이 승인. 선택 입력 생략과 SQL NULL을 구분 |
| D07 | 기본 DRF SessionAuthentication이 항상 익명 401을 반환하지 않으며 CSRF 실패 기본 응답은 HTML일 수 있음 | API.md의 401/403 및 공통 JSON 오류와 실제 구현이 달라질 수 있음 | 인증 MR에서 익명/자격 불일치/권한/CSRF의 우선순위와 JSON 예외 처리를 명시. signup/login 익명 POST에도 csrf_protect를 강제하고 로그인 후 토큰 회전을 테스트 |
| D08 | subject.kind, technical_transferability/technical_relation, filed_at_precision의 전체 wire enum 미정 | 양쪽이 서로 다른 코드값을 사용하거나 unknown을 임의의 긍정으로 해석할 위험 | 실제 코드값을 공개 계약에 확정. 현재 명세는 알려진 예시 unknown/issuer/date만 설명하며 닫힌 enum을 만들지 않음 |

## 3. 분류 2 — 구현 과정에서 결정해도 되는 사항

계약 의미를 바꾸는 결정은 제외한다. 담당 기능 구현 시 작은 MR에서 확정할 수 있는 항목이다.

| ID | 항목 | 결정 범위와 주의점 |
|---|---|---|
| I01 | 인덱스 이름, 중복 FK 인덱스 정리, 부분 날짜 인덱스의 최종 식 | D05/E03의 정렬 의미를 먼저 합의한 뒤 작은 데이터의 실행계획으로 결정. 현재 exact 검색 원칙 유지. HNSW/GIN을 자동 추가하지 않음 |
| I02 | request_id 생성 형식, 안전한 사용자 오류 문구, warning/excluded 코드 확장 | 공통 오류 외피와 확정 HTTP 코드는 유지. 호출부와 fixture를 같은 MR에서 변경 |
| I03 | GMS connect/read timeout, 사용자별 throttle 수치 | RAG.md의 값은 실험안. 실제 한도/비용을 보고 검증하며 429/503/504 구분은 유지. 전역 제한 보장으로 표현하지 않음 |
| I04 | CSRF/세션 cookie의 Secure·SameSite·만료 및 개발 origin 설정 | 기본 이름 sessionid/csrftoken을 명세에 설명했으므로 실제 설정과 비교. 개발 중 localhost/127.0.0.1 혼용 금지. 배포 origin/HTTPS와 함께 검증 |
| I05 | drf-spectacular 호환 버전과 문서 UI 접근 정책 | 승인된 개발 MR에서 버전 확인·고정 후 도입. 이번에는 설치/설정 변경 없음 |
| I06 | 질문 trim/공백 처리, 빈 evidence 구간, 범위 밖 페이지의 오류 처리 | 본격 구현 전 각 API 담당자가 규칙을 명시. 이미 확정된 질문 1~1000자, source offset 및 공통 오류 정책은 변경하지 않음 |

## 4. 분류 3 — 단순 문서 표현 차이와 정상적인 변환

DB 컬럼과 API JSON이 일대일이어야 하는 것은 아니다. 관계 조회·집계·문맥 보강을 통해 응답하는 필드를 구분해야 한다.

| API 필드/표현 | 저장/생성 위치 | 판단 |
|---|---|---|
| company.id/corp_code/name/stock_code/industry_code/profile | Company 원본 필드 | 저장 필드의 직접 직렬화. corp_code는 숫자로 변환 금지 |
| company.analysis_status/available_years | 보고서·승인·벡터 상태에서 서비스 계산 | 계산 필드 자체는 정상. 집계 규칙은 D04 미정 |
| report.selected | 요청 as_of에서 선택한 유효 버전 | 요청별 계산. is_current와 항상 같지 않음 |
| observed_fiscal_year/observed_at | 연결 BusinessReport.fiscal_year/filed_at | 관계 필드의 이름 변환. 사건일이나 DB 생성 시점과 구분 |
| supporting_report_ids | 묶은 반복 관찰의 report_id 목록 | 집계 응답. 별도 M:N 저장 테이블을 만들 필요 없음 |
| company_id/company_name/detail_url | 기존 FK/기업 원장/서버 URL 구성 | 관계 조회 및 표시 필드 |
| first_event_date/event_date | JSONB의 부분 날짜 object 또는 null | OAS object+nullable로 표현. SQL date나 date-time으로 바꾸지 않음 |
| stage/latest_stage | 관찰 stage / 선택된 승인 관찰 집계 | stage의 9개 값은 ERD.md·DBML·OpenAPI에서 일치. 성공 서열이 아님 |
| case.revenue_confirmed | 사업군 하위 제품 중 승인 관찰의 매출 근거 집계 | 단일 observation의 값과 달라도 모순은 아님. 구체 집계는 D04 합의 |
| evidence/citations의 rcept_no/fiscal_year/section_path/source_url | SourceBlock→BusinessReport 관계에서 서버 연결 | DB evidence JSON과 공개 응답 형태 차이는 정상 |
| 저장 evidence의 hash/start/end/claim_key | Snapshot/Observation의 JSON 내부 | API 예시는 공개 quote 중심. JSON 내부 ID는 SQL FK가 아니므로 원문/버전/회사 일치 검사 필요 |
| EvidenceFragment start/end/total_length/next_start | SourceBlock.text의 code point 길이/조각 계산 | 별도 컬럼 없이 계산 가능. JS UTF-16 offset으로 재계산 금지 |
| EvidenceFragment.is_superseded | 보고서 버전 관계/유효본 비교 | 계산 가능. 표시 기준 시점은 구현 시 명시 |
| similarity_score/reason/query/excluded/warnings | 승인 Snapshot과 선택 보고서로 계산 | 추천 결과 테이블을 추가하지 않음. cosine [-1,1], 소수점 6자리, 성공 확률 아님 |
| recommendation.novelty/supporting_cases/caution | 승인 태그·사례·시간 경계로 계산 | known_existing 제외, unknown 유지. 신규성 자체의 DB 컬럼 추가 불필요 |
| RAG answer/unknown/retrieval/request_id | 검색·답변 생성·인용 검사 결과 | 대화 저장 테이블 없음. citations는 실제 검색·제공 원문에서 연결 |
| User email 선택 | Django blank=True의 빈 문자열 허용 | DB NOT NULL과 충돌하지 않음. email unique 아님 |
| ERD enum / DBML varchar note / OAS enum | 저장 방식 미정 / 시각화 표기 / 공개 허용값 검증 | PostgreSQL ENUM 타입 도입을 확정한 것으로 해석하지 않음 |
| ERD datetime / DBML timestamptz / OAS date-time | 같은 timezone-aware 시간의 서로 다른 표현 | UTC 저장/KST 표시, JSON에 Z 또는 +09:00 등 offset 포함 |

도메인 PK는 BigAutoField→bigint→OAS integer/int64이며, 기본 auth.User PK는 AutoField→integer→OAS integer/int32다. 설치된 Django auth 초기 migration과 AuthConfig의 AutoField 정의를 읽어 확인했다. DBML 17개 FK의 양쪽 타입도 일치한다. **현재 실행 중인 DB 스키마를 조회한 결과는 아니다.**

1536차원 벡터는 Snapshot과 DocumentChunk에 각각 존재한다. 두 목적의 벡터를 섞지 않으며 OpenAPI 응답에는 벡터 자체를 노출하지 않는다. 유사도 응답의 embedding_model/dimensions는 메타데이터다. JSON evidence의 source_block_id에 물리 FK 관계선을 추가하지 않은 것도 기존 설계와 일치한다.

## 5. 분류 4 — 실제 설계 오류 또는 불일치

| ID / 우선순위 | 근거와 원인 | 영향 | 권장 해결 방법 / 이번 처리 |
|---|---|---|---|
| E01 / 개발 전 | API reports에 filed_at_precision이 있지만 ERD/DBML에는 저장 위치가 없음. ERD는 일자만 알 때 precision=date 표시만 설명 | filed_at을 자정으로 저장하면 실제 자정 공시와 날짜 정밀도를 구별해 재현할 수 없음 | 정밀도를 필드로 저장할지 기존 메타데이터의 어디에 보존할지 팀 합의. 전체 enum도 결정. 이번 명세에는 기존 응답 필드만 보존하고 DB 컬럼 추가 없음 |
| E02 / 개발 전 | API case detail 설명은 changes와 같은 observation 배열이라고 하지만 예시의 필드가 다름. changes에는 event_key/title/observed_at/supporting_report_ids 등이 있고 상세에는 product_label이 있음 | 같은 Vue 컴포넌트·serializer를 사용하기 어려움. 관찰 제품 범위 및 날짜 의미 혼동 | 공통 관찰 DTO 또는 명시적인 축약 DTO 중 선택. 현재 명세는 두 예시를 각각 스키마화하고 x-design-review 표시. title의 생성 규칙도 D04/D06에서 합의 |
| E03 / 모델 구현 전 | ERD의 case/report/date 인덱스를 이전 DBML에서 (case_id,report_id,event_date)의 JSONB 전체 B-tree로 번역 | 문법상 가능한 인덱스지만 부분 날짜의 시간순 정렬 의미를 구현하지 않음. 앞선 DBML은 확정된 시간 인덱스가 아님 | 구간 계산/정렬을 합의하고, 작은 데이터에서는 Python 정렬 또는 필요 시 표현식 인덱스를 검토. 승인 전 DBML/모델을 임의 수정하지 않음 |
| E04 / 원문 API 구현 전 | API evidence는 offset 생략 시 블록 전문이라고 하면서 최대 20000자 fragment 및 next_start도 규정 | 20000자 초과 블록의 기본 응답/400 여부/다음 페이지 위치를 결정할 수 없음 | 인자 생략 시 첫 제한 조각을 반환할지, 전문 요청을 제한할지 합의. 현 명세는 maxLength=20000을 보존하고 충돌을 설명. 새 offset 기본값은 넣지 않음 |
| E05 / RAG 구현 전 | RAG.md는 응답에서 원문 offset과 정정/과거 버전 여부를 연결·표시하라고 하지만 API citations에는 해당 필드가 없음 | API.md만 구현하면 RAG 출처 카드에서 버전/정확한 fragment 표시 요구를 충족하기 어려움 | Citation에 필드를 추가할지 evidence API 후속 조회로 보강할지 합의. 현재 명세는 API.md의 6개 공개 Citation 필드만 보존 |
| E06 / 해당 기능 구현 전 | DATA_PIPELINE/ERD는 정정 미처리 상태를 data_pending으로 설명. API 공통 409 예시는 analysis_not_ready 등. RAG.md는 공급자 한도 오류에 service_unavailable을 언급하지만 API.md는 ai_unavailable 예시 | 서비스 오류 코드/프론트 분기가 달라질 수 있음. 현재 예시 목록은 닫힌 enum이 아니므로 모든 이름이 금지됐다고 단정할 수는 없음 | 서비스 내부 상태와 공개 error.code 매핑을 표로 확정. 현재 명세는 API.md의 HTTP/오류 예시를 사용하고 code를 열린 문자열로 유지 |
| E07 / 문서 합의 시 | RECOMMENDATION.md는 실제 선택 연도·접수번호를 응답한다고 하지만 API 추천 query에는 rcept_no가 없고 similar query에만 있음 | 추천 응답만으로 선택 공시 버전을 바로 확인하기 어려움 | 같은 쿼리 메타데이터를 공유할지, similar 응답/보고서 조회로 확인하는지 합의. 현재 OpenAPI는 두 API 예시를 분리해 보존 |
| E08 / 문서 표현 정리 | API signup의 password_confirm placeholder는 8자보다 짧고 password와 다른 문자열. evidence 예시의 text 길이도 end/total_length와 다름. 문서 자체가 형태 예시임을 밝힘 | 예시를 그대로 계약 테스트 fixture로 쓰면 실패 | OpenAPI에서만 가입 양쪽 값을 동일한 비밀 아닌 <example-password>로 맞추고, 짧은 evidence 예시의 end/total_length를 실제 code point 길이 9로 맞춤. API.md는 수정하지 않음 |

README의 재무정보·가중치 스코어링 설명과 최종 문서의 재무 차트 보류·단일 cosine는 초기 기획과 현재 MVP 범위의 차이다. gkw_README/ARCHITECTURE/RECOMMENDATION이 이미 범위와 변경 이유를 설명하므로 이번 작업에서 README를 고치거나 API를 추가하지 않았다.

## 6. 검증 결과와 범위

2026-12-08 실제 생성한 `openapi.yaml`을 대상으로 다음을 수행했다. 패키지 설치나 의존성 변경은 없었다. 기존 `backend/.venv`의 Python 표준 라이브러리와 이미 설치된 requests를 사용했다. 검증용 임시 스크립트는 서비스 코드에 포함하지 않았다.

| 검사 | 실제 결과 | 범위/방법 |
|---|---|---|
| YAML 문법 | 통과 | 완성된 YAML 본문을 Swagger 공식 validator에 application/yaml로 전송. 로컬에서는 생성한 YAML 부분집합의 독립 reader로 중복 key 및 원본 구조와의 round-trip 일치도 검사 |
| OpenAPI 구조 | 통과 | https://validator.swagger.io/validator/debug HTTP 200, 응답 `{"schemaValidationMessages":[]}`. 3.0.3 버전을 명세에 고정 |
| 검증기 음성 대조 | 검출 확인 | info.version 누락 문서는 required 오류 반환. 깨진 YAML은 HTTP 400 반환. 정상 문서와 구분됨을 확인 |
| 15개 API 대조 | 15/15 일치 | API.md 엔드포인트 표에서 method+path를 추출해 양방향 집합 비교. 추가/누락 0개 |
| operationId | 중복 0개 | 15개 모두 고유 |
| $ref | 오류 0개 | 내부 참조 200회, 고유 참조 69개 모두 존재. OAS 3.0에서 무시될 $ref 형제 속성 없음 |
| Path/Query/Header | 구조 검사 통과 | path 변수와 required path parameter 일치, 파라미터 중복 없음, 6개 POST 모두 필수 CSRF 헤더, GET body 없음 |
| 인증 범위 | 일치 | me/logout/similar/recommendations/chat 5개 세션 필수. 나머지는 공개/익명+CSRF 구분 |
| 요청·응답·오류 예시 | 검사한 106회 모두 통과 | 재사용 오류를 각 operation에서 확인한 횟수 포함. 독립 검사로 타입/required/nullable/enum/길이/수치/패턴/배열/알 수 없는 요청 필드 및 사용된 날짜/URI 형식을 검사. 기본값과 파라미터/헤더 예시도 검사 |
| 대표 잘못된 값 5개 | 모두 거절 확인 | 누락된 가입 필드, 잘못된 mode, RAG에 embedding 입력, 실재하지 않는 날짜, 범위 밖 cosine. RAG years 중복 입력이 정규화 전 허용되는 것도 확인 |
| 예시 의미 일부 | 통과 | 가입 암호/확인 placeholder 일치, 부분 날짜와 precision 대응, evidence의 code point 길이/offset 일치 |
| DBML 타입/관계 | 통과 | 15개 테이블의 17개 FK endpoint/타입, 기본 User integer/도메인 bigint, vector(1536) 2개 확인 |
| stage enum | 일치 | ERD.md·ERD.dbml·OpenAPI의 9개 값과 순서 비교 |
| 변경 범위/공백 | 완료 시 Git으로 확인 | 기존 파일 및 의존성·모델·migration 수정 없음. commit/push 없음 |

정상 OpenAPI 검증에 제출한 YAML의 SHA-256은 `434818cd777b19a14403367c92e104e96dec5ed01069385adf246312598dd74e`다.

미수행 사항은 다음과 같다.

- Swagger Editor 브라우저에서 실제 파일 import/화면 렌더링 및 Try it out은 수행하지 않았다. 공식 Swagger validator를 통한 YAML/OpenAPI 구조 검증과 구분한다.
- PyYAML/openapi-spec-validator/openapi-schema-validator/drf-spectacular는 설치하지 않았다. 로컬 정식 패키지 기반 검증을 수행했다고 보고하지 않는다. 예시 검사는 이 명세가 사용하는 제약에 대한 별도 검사이며 범용 OpenAPI 구현 검증기가 아니다.
- 실제 Django URL/serializer 응답, 로그인 cookie/CSRF 회전/401·403 순서, DB migration/SQL, 벡터 검색, GMS 호출, 인용 원문/PK 존재 여부는 검증하지 않았다. 모두 실제 구현 후의 계약 테스트 대상이다.
- 동적 현재 날짜, body 바이트 상한, 범위/회사 소유권, JSON 내부 참조, 원문 quote 일치, 정정 cutoff, 승인 및 신규성은 문법 검증으로 증명할 수 없다.

## 7. Swagger Editor 사용 방법

1. [Swagger Editor](https://editor.swagger.io/)에 접속한다.
2. File → Import file에서 `docs/openapi.yaml`을 선택한다. 해당 메뉴가 다른 위치에 있는 UI에서는 왼쪽 편집기의 예제 전체를 지우고 YAML 전체를 붙여넣어도 된다.
3. 오른쪽 화면에서 accounts 5개, companies 2개, industry_radar 6개, benchmark 2개가 보이는지 확인한다.
4. 각 API의 Parameters, Request body, Responses와 하단 Schemas를 검토한다. 특히 필수값/nullable/기본값/enum, 익명 POST의 CSRF, 409/429/502/503/504 예시를 대조한다.
5. 이 문서의 D/E 항목을 팀원과 합의한 뒤 담당 기준 문서와 OpenAPI를 함께 갱신한다. 승인되지 않은 설계를 근거로 서버 코드를 생성하지 않는다.

이번 단계의 `servers: [{url: /}]`는 같은 origin이라는 설계 의도를 나타낸다. 온라인 Editor에서 로컬 Django를 호출할 주소를 확정한 것이 아니다. 현재 API도 미구현이므로 Try it out의 실제 성공은 검증 대상이 아니다. 구현 후에는 같은 origin으로 제공하는 `/api/docs/`에서 검증하는 편이 세션·CSRF 정책과 잘 맞는다. 브라우저의 Cookie 헤더 제약으로 Authorize 입력만으로 세션 cookie 설정/CSRF 처리가 끝나지는 않는다. 테스트를 위해 CORS/CSRF를 해제하지 않는다.

Swagger Editor는 API를 시각화하고 정의를 점검하는 도구다. 파일 가져오기는 [공식 Editor 안내](https://swagger.io/docs/open-source-tools/swagger-editor/)를, cookie 표현은 [공식 Cookie Authentication 안내](https://swagger.io/docs/specification/v3_0/authentication/cookie-authentication/)를 참고한다.

## 8. 향후 drf-spectacular 연동 안내

아래는 **팀 설계 승인 후 별도 개발 MR에서 적용할 예시**다. 이번 작업에서는 실행·설치하거나 Django 파일에 반영하지 않았다. 기존 Django/DRF와 호환되는 drf-spectacular 버전을 확인해 requirements에 고정하는 이유는 실제 serializer 기반 명세 생성과 스키마 검증이다. 새 앱/별도 API 서버는 필요 없다.

기존 settings의 나머지 값을 유지하면서 다음 항목을 추가하는 형태다.

```python
# 승인 후 예시: 기존 INSTALLED_APPS/REST_FRAMEWORK에 병합
INSTALLED_APPS += ["drf_spectacular"]
REST_FRAMEWORK["DEFAULT_SCHEMA_CLASS"] = "drf_spectacular.openapi.AutoSchema"

SPECTACULAR_SETTINGS = {
    "TITLE": "INDUSTRY RADAR MVP API",
    "VERSION": "1.0.0",
    "OAS_VERSION": "3.0.3",
    "COMPONENT_SPLIT_REQUEST": True,
    "SERVE_INCLUDE_SCHEMA": False,
}
```

`REST_FRAMEWORK`가 아직 없으면 먼저 기존 설정을 확인해 dictionary를 정의한다. 위 한 줄을 미정의 변수에 그대로 실행하지 않는다. 세션 앱·middleware/CSRF 및 인증 예외 처리는 원래 인증 기능 MR에서 구현하며 스키마 패키지가 대신 구현해 주지 않는다.

```python
# 승인 후 예시: 기존 urlpatterns에 추가
from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns += [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
```

- `/api/schema/`: 실제 serializer/view에서 생성한 OpenAPI.
- `/api/docs/`: Swagger UI.
- `/api/redoc/`: ReDoc.

실제 view에는 `@extend_schema`로 현재 명세의 operationId·앱 태그·query/path/header·요청/응답 serializer·정상/오류 예시를 연결한다. DB 저장 모델을 그대로 공개 응답으로 노출하지 않는다. SerializerMethodField나 집계 DTO의 타입은 명시하고, 익명 GET의 security 및 POST의 CSRF는 자동 추론 결과를 별도 확인한다. `@extend_schema` 설명만으로 CSRF가 강제되지는 않는다.

공식 근거: [drf-spectacular 연동/뷰](https://drf-spectacular.readthedocs.io/en/latest/readme.html), [OAS_VERSION 등 설정](https://drf-spectacular.readthedocs.io/en/latest/settings.html), [extend_schema와 검증 workflow](https://drf-spectacular.readthedocs.io/en/latest/customization.html).

## 9. 설계 명세와 실제 구현의 불일치 방지

기준을 세 개로 나눈다. ERD.md는 저장/무결성, API.md와 승인된 openapi.yaml은 외부 HTTP 계약, 구현 serializer/view에서 생성한 schema는 **현재 구현이 설명하는 상태**다. 자동 생성됐다는 이유만으로 승인된 계약을 덮어쓰지 않는다.

1. 모델/상태/필드 의미 변경은 담당 기준 문서에서 먼저 합의하고 ERD.dbml/API.md/openapi.yaml의 관련 부분을 같은 MR에서 수정한다. 미정 D/E 항목에는 결정과 담당자를 남긴다.
2. 기능 MR마다 실제 serializer 응답과 승인된 예시 fixture를 계약 테스트로 비교한다. 현재·과거 cutoff, null/unknown, 데이터 미준비, 빈 목록, 예외/CSRF JSON, RAG 인용을 포함한다.
3. 승인 후 CI에서 생성 명세를 별도 artifact로 출력한다. 아래는 향후 명령 예시이며 이번에는 실행하지 않았다. artifact 디렉터리는 CI에서 준비한다.

   ```powershell
   .\backend\.venv\Scripts\python.exe backend/manage.py spectacular --file artifacts/openapi.generated.yaml --validate --fail-on-warn
   ```

4. 사람이 읽는 설명/컴포넌트 이름/키 순서 차이와 계약 차이를 구분한다. `$ref`를 따라 정규화한 뒤 method+path, operationId, required/nullability/type/format/enum/range/default, 인증, 파라미터, HTTP 응답을 비교한다. 수동·생성 명세의 원문 문자열 동일성만 검사하지 않는다.
5. 첫 기능 개발 중에는 15개 계약 중 아직 미구현인 API를 명시한 추적표를 사용한다. 미구현 경로를 삭제해 차이를 없애거나 모든 15개가 구현된 것처럼 보고하지 않는다. 구현 완료 시 업무 API 집합이 정확히 15개인지 검사한다. `/api/schema/`, `/api/docs/`, `/api/redoc/`는 향후 문서 도구 경로로 별도 분류해 업무 API 개수와 구분한다.
6. 패키지 업데이트 시 schema diff를 리뷰한다. 기존 필드 삭제/타입 변경/nullable 축소/필수 요청 증가/enum 축소는 호환성 영향과 Vue 수정 여부를 함께 확인한다.

OpenAPI 3.0.3의 nullable·Reference Object·security 표현 기준은 [공식 명세](https://spec.openapis.org/oas/v3.0.3.html)를 따른다. 정적 명세가 올바르다는 결과와 실제 서버가 계약을 지킨다는 결과는 각각 확인한다.

## 10. 팀 논의 순서

먼저 E01의 공시 정밀도 보존, D01~D03의 필드 길이·검토 상태·승인자 FK 정책을 확정한다. 다음으로 D04/D06과 E02의 집계/관찰 응답을 정리하고, E03~E05의 부분 날짜 정렬·긴 근거 기본 조회·RAG 인용 표시를 합의한다. 공개 오류 코드(E06)와 실제 선택 공시 메타데이터(E07)를 맞춘 뒤 모델/API 계약을 승인한다.

그다음에만 DEVELOPMENT_PLAN의 공통 모델·인증→소수 seed→기업/근거→추천→RAG 순서로 개발한다. 이번 작업에서는 DB 데이터·기존 파일·의존성·모델·마이그레이션을 변경하지 않았고 commit/push를 수행하지 않았다.

## v2 결정·미정 추적 — 2026-12-10

| 항목 | 현재 처리 | 검증/남은 일 |
|---|---|---|
| E01 공시 정밀도 | ERD/DBML에 filed_at_precision Char16·date/datetime/unknown 추가, API/OAS 동기화 | 출처 기반 backfill·모델 미구현 |
| E03 JSONB 날짜 인덱스 | DBML의 전체 JSONB 시간 인덱스 제거, case/report 조회·Python 부분 날짜 정렬 | SQL 실행계획·최종 정렬 테스트 필요 |
| E04 긴 원문 기본 조회 | 생략 시 첫 최대 20000 code point 조각, next_start | 구현 테스트 필요 |
| E05 RAG 출처 위치/버전 | Citation 선택 start/end 쌍·is_superseded, evidence 후속조회 | 실제 직렬화 테스트 필요 |
| E06 오류 매핑 | data_pending→409 analysis_not_ready, GMS→503 ai_unavailable | 내부/공개 매핑 구현 |
| E07 추천 공시 | query.rcept_no 필수 추가 | 예시/OAS 반영, 구현 필요 |
| E02 관찰 DTO | 기존 두 구조 보존, 공통/축약 의미 아직 미정 | 구현 전 팀 합의 |
| D01~D06/D08 | 기존 필드 길이·검토 상태·승인자 삭제·집계·null·enum 미정 보존 | 새 Post/Comment는 ERD 명세 확정, 기존까지 임의 확정하지 않음 |
| D07 세션/오류 | 기존 권고 유지, 최종 인증·origin 미정 | 익명 401/CSRF JSON·세션 middleware 미구현 |
| 신규 | Post/Comment CRUD·작성자·페이지, 추천 AI explanation | 25 operation·19 path, 전부 미구현 |

v2 승인 범위는 기획·문서·제출 작성본·GitLab 공유다. 코드/DB/운영 배포·MR 병합은 포함하지 않는다. 구현 전 미정 사항을 팀과 확정하고 ERD/API/OAS/UI를 같은 MR에서 갱신한다. 자동 생성 schema가 승인 계약을 덮어쓰지 않는다.
