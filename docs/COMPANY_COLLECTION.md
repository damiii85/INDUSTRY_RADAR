# 기업분석 1단계: 사업보고서 수집

기존 Company·BusinessReport 모델을 사용한다. 신규 의존성이나 migration은 없다.
이 단계는 기업 개황과 사업보고서 원문을 저장하며, AI 분석 결과는 생성하지 않는다.

## 실행

Docker Desktop과 프로젝트 DB를 실행하고 기존 migration 적용 상태를 확인한다.
DB를 새로 만들거나 기존 볼륨을 삭제하지 않는다. 루트 `.env`의 기존
`DART_API_KEY`를 사용하며 키를 명령 인자로 전달하지 않는다.

```powershell
docker compose up -d db
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
.\backend\.venv\Scripts\python.exe backend/manage.py collect_dart_report --corp-code 00164742 --year 2024
```

예시는 현대자동차 고유번호다. 실제 수집 대상에 맞게 8자리 고유번호를 지정한다.
`--year`는 접수연도가 아닌 사업연도다. 기본 접수일 검색 범위는 해당 연도
1월 1일부터 실행 당일까지다. `--start 20250101 --end 20261214`로 범위를
명시할 수도 있다. 검색 범위가 좁으면 그 이후의 정정 보고서를 찾지 못한다.

## 저장과 재실행

- 기업 개황은 Company.profile과 조회 시각에 저장한다. 산업 분류·태그와 지원
  기업 여부는 임의로 확정하지 않는다.
- 최종 사업보고서 목록에서 제목의 결산 기간으로 사업연도를 확인한다.
  서로 다른 결산월이 있으면 추측하지 않고 검토 오류로 중단한다.
- 원문 ZIP은 `data/raw/dart/<corp_code>/<rcept_no>.zip`에 저장한다.
  DB에는 `data/raw` 기준 상대 경로, SHA-256, 인증키 없는 DART 열람 링크를 남긴다.
- 같은 접수번호·같은 원문은 `unchanged`, 새 보고서는 `created`를 출력한다.
  동일 접수번호의 원문이 달라지면 덮어쓰지 않고 중단한다.
- 새 정정 보고서는 이전 보고서를 보존하고 supersedes로 연결한다.
  이전 보고서의 is_current만 내린다. 더 오래된 보고서로 되돌리지 않는다.
- 접수 시각은 API가 제공하는 날짜 정밀도로 기록한다. analysis_state는 pending이다.
- 제한된 크기로 다운로드하고, ZIP 경로·용량과 오류 XML의 DTD/엔티티를 검사한다.
  원문 ZIP은 해제하지 않는다. API 오류·네트워크 오류는 안전한 코드로 표시한다.
  DART_020은 호출 한도 오류이므로 중단 후 이용 현황을 확인한다.

파일과 DB는 하나의 트랜잭션이 아니다. DB 저장 실패 시 원문 파일이 남을 수 있고,
재실행은 같은 해시의 파일을 재사용한다. 현재 다운로드는 재실행 시에도 수행한다.
철회 상태 자동 동기화와 전체 정정 이력 수집은 후속 범위다.

## 검증

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py test industry_radar --settings=config.settings_collection_test --noinput
```

외부 API는 가짜 응답을 사용하고 DB는 메모리 SQLite로 격리한다. 중복·정정·이전
보고서 거부·원문 변경·연도 구분·ZIP 경로·XML 엔티티·네트워크/한도 오류를 검증한다.
이 검증은 PostgreSQL의 동시 실행 잠금이나 실제 OpenDART 응답 검증을 대체하지 않는다.

2026-12-14 로컬 검증: Django check와 위 테스트 10개 통과.
Docker DB healthy 및 companies/industry_radar migration 적용 확인.
현대자동차 2024년 사업보고서(접수번호 20250312001148)를 실제 OpenDART에서
수집해 PostgreSQL에 저장했다. 첫 실행 created, 재실행 unchanged이며 해당 연도
보고서 1건, 원문 파일 존재, DB SHA-256 일치, analysis_state=pending을 확인했다.

기준: [공시검색](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019001),
[원문 ZIP](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019003).

## 2단계: 사업 내용 파싱

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py parse_dart_report --receipt 20250312001148
```

`business-xml-v1` 버전으로 II. 사업의 내용의 문단·표를 SourceBlock에 저장한다.
본문과 표 안 문단의 중복을 피하고, 표 셀의 병합 정보와 원문 멤버명·줄·XPath·
보정 진단을 보존한다. XPath는 파싱된 XML 트리 기준이며 보정 시 원문 트리와
동일함을 보장하지 않는다. 원본 ZIP과 해시는 그대로 보존한다.

엄격한 XML 파싱에 성공한 문서는 ready, 보정 또는 복구를 수행한 문서는
전체 quarantined로 저장한다. 알 수 없는 꺾쇠 문자열은 텍스트로 보존하고
보정 횟수를 기록한다. 격리 블록을 자동 승인하거나 active_parser_version을
설정하지 않는다. XML DTD·엔티티, 원문 해시 불일치는 중단한다.
같은 버전 재실행은 내용 일치를 확인하고 unchanged를 반환한다.
규칙 변경 시 새 파서 버전을 사용하고 기존 블록을 덮어쓰지 않는다.

2026-12-14 검증: 수집·파싱 테스트 총 16개 통과. 실제 보고서에서 문단 148개,
표 43개를 저장하고 재실행 unchanged를 확인했다. 모두 복구 문서에 속해
quarantined 상태이며 분석 대기 상태와 활성 파서 버전은 변경하지 않았다.
추출된 내용의 완전성 및 의미 정확성 검토는 아직 수행하지 않았다.

다음 순서:

1. [DB 조회 안내](DB_VIEWING.md)로 블록과 원문을 비교해 누락·손상 확인.
2. 파싱 보정·격리 정책을 검토하고 분석에 사용할 검증된 블록 세트를 결정.
3. 근거 블록 ID를 포함하는 AI 구조화 스키마·검증을 구현.
4. 검증된 결과를 CompanySnapshot에 저장하고 기업 상세 API와 연결.

## 3단계: 근거 기반 AI 기업분석

파서 v2는 기존 v1을 보존한다. 복구 문서 중 원본 P 조각이 별도로 엄격 XML
파싱에 성공하고 텍스트 및 가장 가까운 절 제목이 일치한 문단만 ready로 분류한다.
표와 검증 실패 문단은 계속 격리한다. 이것은 파싱 검증이며 의미 승인과 다르다.
실제 v2 결과는 ready 141개, quarantined 50개다. 활성 파서 버전은 아직 설정하지 않는다.

```powershell
# API 호출 없이 입력과 JSON Schema 확인
.\backend\.venv\Scripts\python.exe backend/manage.py analyze_dart_report --receipt 20250312001148 --prepare
# 실제 호출: 구조화 최대 1회 + 임베딩 최대 1회, 자동 재시도 없음
.\backend\.venv\Scripts\python.exe backend/manage.py analyze_dart_report --receipt 20250312001148
```

루트 `.env`의 GMS_KEY/GMS_BASE_URL/LLM_MODEL/EMBEDDING_MODEL을 사용한다.
기존 키를 덮어쓰거나 명령 인자로 전달하지 않는다. 전체 모델 카탈로그는 추측하지 않는다.
현재 입력은 사업 개요·제품·연구·기타 절의 검증된 문단 18개, 6,342자 표본이다.
보고서 전체 분석이나 표 분석이 아니다. 정확한 입력은
`data/processed/company_analysis/input-20250312001148.json`에서 확인한다.

응답은 5개 사실 배열과 단계·주체·부분 사건일·근거를 갖는다. 서버는 허용 ID,
제공한 조각 안의 정확한 인용, 형식·날짜를 검증한다. 본사/연결실체의 실제
사업·제품 사실만 비교용 feature_text로 구성하고 임베딩을 요청한다.
임베딩은 실제 1,536차원·유한수·비영 벡터를 검사한 뒤 저장한다.

CompanySnapshot은 review_required/is_active=false로 저장하며 기존 승인 데이터를
교체하지 않는다. 의미 정확성, 주체와 단계, 표본 누락은 사람 검토가 필요하다.
BusinessCase/CaseObservation 생성·추천·RAG는 이 명령에 포함되지 않는다.

실행별 JSON 기록과 성공 단계 캐시는 `data/processed/company_analysis/`에 저장된다.
동일 처리 키의 완료 snapshot은 재호출하지 않는다. 구조화 성공 후 임베딩 실패 시
다음 수동 실행은 검증된 구조화 캐시부터 재개한다. 같은 입력/버전/모델/주소의
과거 캐시는 현재 계정의 모델 지원을 재검증한 증거로 해석하지 않는다.
실패 실행도 별도 run_id 파일로 남긴다. 진행 잠금 파일은 비정상 종료 시 남을 수
있으므로 실행 프로세스 확인 없이 삭제하지 않는다. 인증키·인증 헤더는 저장하지 않는다.

2026-12-14 실제 실행: HTTP 401(AI_HTTP_401_NO_RETRY)로 중단.
CompanySnapshot 0건이며 실제 임베딩 요청은 수행하지 않았다. GMS 인증 수정 후
수동 재검증이 필요하다. 수집·파싱·AI 격리·실패 후 캐시 재개 테스트 총 34개 통과.

동일 날짜 후속 검증: 사용자 키 수정 후 실제 분석·임베딩 성공.
CompanySnapshot 1번에 사실 11개와 인용 14개 기계 검사 결과를 저장했고,
실제 임베딩 차원은 1,536이다. 재실행 unchanged로 추가 호출 없이 기존 결과를
반환했다. 분석 호출 17.148초/9,591토큰, 임베딩 2.024초/69토큰은 이번 단일
관측이다. 실제 GMS 청구 크레딧은 미확인이다. 의미 검토 전이므로 review_required,
is_active=false를 유지한다.

## 조사 화면 피드백 후 데이터·파서 보완

2026-12-14: 현대자동차 2023년(20240313001451), 2025년(20260318001394)을
추가 수집했다. 현재 2023~2025 보고서 3건이며, 추가 보고서에 GMS 구조화는 실행하지 않았다.
2024년의 기존 AI 결과 1건과 원문·블록 버전은 보존한다.

business-xml-v3는 개별 P 조각의 단독 ampersand만 이스케이프한 후 엄격하게 파싱하고
본문·절 제목 일치를 검증한다. 구조 복구나 알 수 없는 태그 보정이 필요한 조각은 계속 격리한다.
source_locator에 isolated_original_ampersands_escaped를 남기며 v1/v2를 덮어쓰지 않는다.

실제 v3: 2023년 194개 중 ready 149개, 2024년 191개 중 ready 143개,
2025년 212개 중 ready 147개. 나머지는 quarantined다. active_parser_version은
자동 승인하지 않는다. 새 파서 버전으로 분석 관리 명령을 실행하면 입력/처리 키도 달라질 수 있다.
보고서 API의 사업개요는 파싱 검증된 원문 발췌이며 AI 구조화 승인이나 추천 결과가 아니다.
