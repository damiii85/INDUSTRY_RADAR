# 기업 전체 탐색·업종 분류·가입 동의 개선

2026-12-23 · `feature/company-discovery-consent`. 기존 README·START_HERE와 migration은 변경하지 않았다. 운영 배포·commit·push는 실행하지 않았다.

## 문제와 변경

원장 120,359개를 기업명순으로 보여 주면 짧은 이름의 보고서 미수집 기업부터 나타났다. 첫 화면은 예시 기업 중심이고, 업종에는 코드나 팀 내부 분류가 그대로 표시됐다. 실제 개발 DB에는 보고서 보유 기업 12개·보고서 57건·업종 코드 보유 기업 11개만 있었다.

- `/companies`에 들어오면 검색어 없이 전체 목록을 읽는다.
- 기본 순서는 **현재 유효·비철회 보고서 보유 → 종목코드 보유 → 종목코드·기업명·고유번호**다. 기업명순도 선택할 수 있다. 검색 시에는 기존 정확 일치·접두·부분 일치 우선순위를 유지한다.
- 업종별 칩·드롭다운, 보고서 있는 기업만 보기, 사업연도 필터를 함께 사용할 수 있다. 검색·필터·정렬·페이지는 URL로 복원한다.
- ‘전체 기업 원장 수’와 ‘보고서 보유 기업 수’를 별도로 표시한다. 원장 수를 보고서 수집 실적으로 표시하지 않는다.
- 기업명·업종 코드·업종 표시명·보고서 수집 연도·분석 상태를 함께 보여 준다. 미수집 기업과 짧은 이름의 기업도 원장에서 제거하지 않는다.

## 업종 분류 근거와 한계

`companies/industries.py`는 DART 기업개황에 기록된 숫자 업종 코드의 앞 두 자리를 탐색용 상위 분류에 연결한다. 원문 `industry_code`, 팀 분류 `industry_category`, 회사 개황을 이 작업에서 재분류해 덮어쓰지 않는다. 3·4·5자리 코드를 같은 상위 분류로 묶되 임의로 0을 붙이거나 정밀도를 늘리지 않는다.

표시명은 한국표준산업분류 중분류를 참고한 짧은 탐색용 이름이다. 개별 기업의 원본 코드가 어느 개정판에서 부여됐는지까지 검증한 결과는 아니므로, 이를 11차 코드로 변환한 데이터라고 해석하지 않는다. 코드가 없거나 형식·상위 분류가 확인되지 않으면 `unknown / 분류 미확인`으로 남긴다. 이름·수집 대상의 임시 산업 묶음으로 업종을 추정하지 않는다.

공식 참고: [OpenDART 기업 원장 필드](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019018), [기업개황 업종 코드](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019002), [공식 한국표준산업분류 중분류 표, 부록 35쪽](https://mods.go.kr/boardDownload.es?bid=5185&list_no=444081&seq=1). 기업 원장 자체에는 업종 코드가 없으므로 전체 원장 탐색과 전체 기업의 업종 정보 확보는 별개의 작업이다.

목록 요청은 저장된 데이터만 읽으며 DART·GMS를 호출하지 않는다. `filters.industry_groups`의 기업 수·보고서 보유 기업 수는 전체 저장 원장 기준이다. 같은 보고서가 여러 연도에 있어도 기업 수는 한 번만 집계한다.

## 보고서 추가 수집

기존 [120개사 대상 목록](data/collection_targets_120.csv)을 로컬 기업 원장 종목코드와 1:1 대조했다. 이름으로 기업을 선택하지 않았다. 2024·2025 사업연도, 접수일 상한 2026-12-23으로 기존 `collect_report_batch`를 실행했다. DB는 Git 제외 `temp/backups/before-discovery-20261223.dump`에 사전 백업했다.

| 지표 | 수집 전 | 보고서 수집 후 |
|---|---:|---:|
| 기업 원장 | 120,359 | 120,359 |
| 현재 보고서 보유 기업 | 12 | 120 |
| 저장 보고서 전체 | 57 | 269 |
| 업종 코드 보유 기업 | 11 | 119 |
| SourceBlock 전체 | 이번 작업 전 별도 집계 안 함 | 49,140 |
| 재무 스냅샷 전체 | 103 | 516 |

240개 기업·연도 조합에서 **신규 수집·파싱 212건, 기존 보고서 보존 22건, 미확보 6건**이다. 신규 보고서는 모두 기존 UTF-8 파서 v3로 처리됐다. 원문·승인·벡터·기존 회원 데이터는 보존했고 AI 구조화·임베딩 호출 및 자동 승인은 0회다.

| 기업 | 사업연도 | 미확보 사유 |
|---|---|---|
| 에이치디현대인프라코어 | 2025 | `DART_ANNUAL_REPORT_NOT_FOUND` |
| 에이치디현대미포 | 2024·2025 | `DART_ANNUAL_REPORT_NOT_FOUND` |
| OCI홀딩스 | 2024 | `DART_014` 원문 미제공 |
| 현대제철 | 2025 | `DART_014` 원문 미제공 |
| 로보스타 | 2025 | `DART_014` 원문 미제공 |

미확보는 이번 범위의 조회 결과이며 기업이나 보고서가 영구히 없다는 판정이 아니다. 수집 후 대상 범위의 확보 보고서 234건(119개사, 2024년 118건·2025년 116건)은 원문 ZIP 해시·문단/표 텍스트 해시·중복·내부 본문 검사를 모두 통과했다. 전체 269건에는 기존 다른 연도와 감사보고서가 포함된다. 검토된 활성 분석·사례·승인 관측은 각각 기존 7건을 유지하며, 수집량을 분석 승인량으로 사용하지 않는다.

같은 기간에 기존 `collect_company_financials`로 연결(CFS) 204건·별도(OFS) 209건, 총 413개 재무 스냅샷을 추가했다. 기존 연결 20건·별도 22건은 캐시를 재사용했다. 연결 10개·별도 3개의 보고서·회계 범위 조합은 응답이 없어 보류했고 수집 오류는 0건이다. 연결과 별도를 다른 기업·보고서 수로 세지 않는다. 신규 기업의 매출액·매출원가 등은 검증된 계정이 있을 때 기존 비교·RAG 경로에서 이용할 수 있다. 제품별 신사업 매출이나 AI 의미 승인 데이터를 자동 생성한 것은 아니다.

### 재현

수집 manifest와 진행·감사 기록은 Git 제외 `data/processed`에 저장된다. 다른 PC에서는 기존 120개 대상 CSV를 DART 원장에 대조해 같은 `years=[2025, 2024]`, `as_of=20261223` manifest를 먼저 준비한다. API 키를 manifest·명령 인자에 넣지 않는다.

```powershell
# 기본 명령은 계획만 출력
.\backend\venv\Scripts\python.exe backend/manage.py collect_report_batch --manifest data/processed/discovery-20261223-targets.json

# 누락 범위만 실제 수집·파싱
.\backend\venv\Scripts\python.exe backend/manage.py collect_report_batch --manifest data/processed/discovery-20261223-targets.json --skip-existing --legacy-encoding-fallback --apply

# 원문·파싱 무결성 읽기 검사
.\backend\venv\Scripts\python.exe backend/manage.py audit_report_corpus --manifest data/processed/discovery-20261223-targets.json --output data/processed/discovery-20261223-audit.json

# 저장한 보고서의 재무 보강. 기존 스냅샷은 재호출하지 않음
.\backend\venv\Scripts\python.exe backend/manage.py collect_company_financials --from-year 2024 --to-year 2025 --scope CFS --apply
.\backend\venv\Scripts\python.exe backend/manage.py collect_company_financials --from-year 2024 --to-year 2025 --scope OFS --apply
```

이번 PC의 Python은 `backend/venv`를 사용했다. 팀원의 가상환경 경로가 `.venv`이면 그 경로로 바꾼다. `--skip-existing`은 저장된 현재 보고서를 보존하는 보충 수집 옵션이며 최신 정정본 조회가 아니다. 기존 진행 기록의 완료·누락·실패·보존 항목은 같은 manifest 재실행에서 자동 재시도하지 않는다. 새 기준일 조회는 새 manifest로 구분한다.

`--legacy-encoding-fallback`은 `PARSER_UNSUPPORTED_ENCODING`일 때만 기존 CP949 파서를 별도 버전으로 사용한다. 최초 거부 코드를 기록하고, 해시·원문 무결성 오류에는 대체 파서를 시도하지 않는다. 자동 승인·파서 활성화는 하지 않는다.

## 일반·소셜 가입 동의

일반 가입은 한 줄의 ‘필수 항목 전체 동의 + 상세 보기’를 기본으로 한다. 펼치면 기존 목적·항목·보유기간·거부 안내와 이용약관·개인정보·필수 쿠키의 개별 체크·원문 링크가 보인다. 전체 체크는 세 개의 개별 입력을 함께 설정하며 미리 선택하지 않는다.

가입 화면의 Google/카카오 버튼은 일반 아이디·비밀번호나 위쪽 동의 상태를 요구하지 않고 별도 동의창을 연다. 동의창의 ‘동의하고 계속하기’에서만 기존 소셜 시작 API를 호출한다. 취소·닫기는 가입과 동의 기록을 만들지 않는다. 기존 소셜 로그인은 `login_only=true`를 유지한다. 서버 동의 검증·문서 버전·해시·콜백 계약, 정책 문서 내용과 기존 회원 동의 기록은 바꾸지 않았다.

## 검증과 남은 확인

- 관련 검사 72개 통과. 전체 네 업무 앱 검사 342개 중 **338개 통과·4개 건너뜀**. 제외된 실호출·DB 전용 검사를 전체 통과로 세지 않는다.
- Node 기존 회귀 검사 9개 통과. Vue 프로덕션 빌드 통과.
- OpenAPI 문서 검증과 실제 PostgreSQL 목록 응답 7종(전체, 업종+보고서, 업종+연도, 미분류, 보고서+페이지, 검색, 기업명순)의 스키마 대조 통과.
- 실제 Chrome 데스크톱에서 첫 목록, 업종 선택·보고서 보유 필터·URL 복원, 일반 가입 한 줄·상세 열기, Google/카카오 전용 동의창·미동의 버튼 비활성·취소를 확인했다. 실제 계정 생성·제공자 인증·유료 AI는 실행하지 않았다.
- 기존 Playwright 공개 탐색 스크립트·fixture 내보내기를 변경된 계약에 맞췄다. 이번 브라우저 확인은 computer-use로 수행했으며 해당 자동 스크립트와 모바일 브라우저 검사는 미실행이다.
- 별도 `backend/config/tests` 검사 19개는 **18개 통과·기존 배포 설정 검사 1개 실패**다. `test_https_cookies_origin_and_current_auth`는 명시적 `AI_DAILY_LIMITS_ENABLED=false`도 강제로 true가 되길 기대하지만 현재 배포 설정은 환경변수 false를 허용한다. 두 파일은 HEAD와 동일하며 이번 변경 대상이 아니다. 이 실패를 통과로 표시하거나 배포 정책을 임의 변경하지 않았다.
- 현재 DB의 나머지 120,240개 기업은 업종이 미확인이다. 전체 기업을 탐색할 수 있지만 모두 업종별로 분류됐다고 표시하지 않는다.

공개 API 응답·수집 결과 요약은 로컬 `data/processed/discovery-20261223-review.json`, 원문 검사는 `discovery-20261223-audit.json`, 진행 내역은 `report-batches/96b53fbb9450330f300a4bd8bbc34c28a6a6eb1f23ff8804470a685975cdc186/progress.json`에서 확인한다. 이 파일들과 실제 DB·원문은 Git으로 자동 전송되지 않는다. 운영 반영 시 코드와 공개 데이터·원문을 함께 이전해야 한다.

## 운영·팀원 데이터 이전 준비

Git 제외 `temp/backups/discovery-20261223/`에 공개 모델 12종의 `public-data.jsonl.gz`, 공시 원문을 원래 상대 경로로 묶은 `dart-raw.zip`, 파일·원문 해시 `manifest.json`을 준비했다. 회원·세션·게시물·개인 분석·검토자 계정 참조는 내보내지 않았다. 자동 업로드·운영 DB 복원은 수행하지 않았다.

새 데이터베이스에 해당 코드의 migration을 적용한 뒤 `loaddata`로 공개 fixture를 읽고, 원문 묶음은 `data/raw` 아래에서 원래 `dart/<corp_code>/<receipt>.zip` 경로로 복원한다. 대상 DB에 이미 데이터가 있으면 PK·원문·정정·회원 연결을 확인하는 별도 이전 계획이 필요하다. 기존 운영 DB에 전체 fixture를 무작정 덮어쓰지 않는다. 기본 절차는 [배포 기록](DEPLOYMENT_AWS_VERCEL.md)의 데이터 이전 절을 따른다.
