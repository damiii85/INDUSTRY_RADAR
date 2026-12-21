# 사업보고서 500건 이상 확보

2026-12-17 사용자가 인정 단위를 **기업별·연도별 사업보고서 500건**으로 확인했다.
청크·문단·임베딩·동일 연도의 정정본을 추가 건수로 세지 않는다.
README와 START_HERE의 초기 5개사·15건 실적 및 단위 미확정 문구는 당시 기록이며 현재 집계와 다르다.
README·START_HERE는 이번 작업에서 수정하지 않았다.

## 범위와 재현

[후보 목록](../data/collection_targets_120.csv)은 종목코드 기준 120개사다.
sampling_category는 후보 선정용 임시 묶음으로, 검증된 주 업종이나 Company.industry_category가 아니다.
공시의 실제 사업·업종은 별도 검토한다. 이 목록으로 업종별 추천 가중치나 산업 분포를 주장하지 않는다.
기존 OpenDART corpCode.xml 캐시에서 각 종목코드에 기업코드가 하나씩 매칭됨을 확인했고,
수집 시 company API의 종목코드와 다시 대조한다.

수집 범위는 2021~2025년, 접수일 상한은 2026-12-17이다. 이 기준일에 조회한 최신 접수본을
보존하는 회고용 corpus이며, 과거 시점에 정정 전 문서를 알고 있었다는 의미가 아니다.
2021년 사업보고서가 2024년에 정정 접수될 수 있으므로 사업연도는 문서의 결산기간으로 확인한다.

```powershell
# 아래 manifest는 로컬 기업코드 대조 결과이며 키를 포함하지 않는다.
.\backend\.venv\Scripts\python.exe backend/manage.py prepare_report_batch --download --as-of 20261217 --output data/processed/bulk-2026-12-17/targets.json
.\backend\.venv\Scripts\python.exe backend/manage.py collect_report_batch --manifest data/processed/bulk-2026-12-17/targets.json
.\backend\.venv\Scripts\python.exe backend/manage.py collect_report_batch --manifest data/processed/bulk-2026-12-17/targets.json --apply
.\backend\.venv\Scripts\python.exe backend/manage.py audit_report_corpus --output data/processed/bulk-2026-12-17/audit-final.json
```

prepare_report_batch의 --download는 기업 원장 API 1회 호출이다. 기존 ZIP이 있으면
--corp-codes 경로를 대신 주어 외부 호출 없이 대조한다. 종목코드가 없거나 중복이면 임의로 고르지 않는다.
기존 manifest가 다른 내용이면 덮어쓰지 않는다.
collect_report_batch의 기본 명령은 무호출 계획이다. --apply는 최대 120개사·5개년,
--limit는 해당 실행의 시도 수를 제한한다.
기존 DartClient·collect_annual_report·parse_report를 재사용하고 회사/목록 응답은 실행 범위별로 캐시한다.
수집은 한 프로세스에서 직렬 실행하며 동일 manifest의 동시 실행은 lock 파일로 차단한다.
API 키·인증 URL·회원 정보는 manifest에 저장하지 않는다. 원문 ZIP·수집 기록은 Git 제외다.

완료/누락/실패 지점은 각 시도 직후 임시 파일→rename으로 기록한다.
동일 manifest 재실행은 기록된 parsed/missing/failed를 건너뛰고 미시도 지점부터 이어간다.
실패를 묵시적으로 재시도하지 않는다. API 제한·통신·무결성 오류는 전체 수집을 중단하고,
파서가 거부한 원문은 보존·실패 기록 후 다음 보고서를 처리한다.
강제 종료 후 running.lock이 남으면 해당 PID의 종료를 확인한 뒤 잠금만 정리한다.
새 접수본을 반영하려면 새 기준일로 별도 manifest를 만든다. 캐시는 실시간 갱신을 뜻하지 않는다.

## 집계와 품질

600개 후보 조합을 모두 확인했다. 이번 후보 목록 기준 **120개사·584개 논리 보고서**를 확보했고,
**581건이 내부 본문 검사 기준을 통과**했다. 시작 시 DB 9개사·27건에서 전체 121개사·587건으로
확대됐다. 신규 보고서는 560건이며 기존 27건을 신규 실적으로 다시 세지 않았다.

| 구분 | 이번 후보 목록 | DB 전체 |
|---|---:|---:|
| 수집 기업 | 120 | 121 |
| 기업별·연도별 논리 보고서 | 584 | 587 |
| 원문 ZIP SHA256 일치 | 584 | 587 |
| 파싱·블록 SHA256 검사 | 584 | 587 |
| 내부 본문 검사 통과 | 581 | 584 |

| 사업연도 | 후보 목록의 확보 보고서 |
|---|---:|
| 2021 | 114 |
| 2022 | 118 |
| 2023 | 118 |
| 2024 | 118 |
| 2025 | 116 |

최초 v3 파싱은 484건 성공했고 100건은 PARSER_UNSUPPORTED_ENCODING으로 거부됐다.
해당 100건 모두 별도 CP949 파서로 재파싱·저장했다. 최초 실패 기록을 성공으로 덮어쓰지 않고
별도 복구 기록과 최종 DB 감사를 통해 합산했다. 같은 보고서를 두 번 집계하지 않았다.

누락 16건은 DART_014 원문 미제공 8건과 목록에서 해당 사업연도를 찾지 못한 8건이다.
이번 조회 결과의 누락이며 보고서가 영구히 없다는 뜻이 아니다.

| 기업 | 사업연도 | 사유 |
|---|---|---|
| LG이노텍 | 2023 | DART_014 |
| HPSP | 2021 | 해당 연도 사업보고서 미발견 |
| 에이치디현대인프라코어 | 2025 | 해당 연도 사업보고서 미발견 |
| 에이치디현대미포 | 2024·2025 | 해당 연도 사업보고서 미발견 |
| 코오롱인더 | 2021 | DART_014 |
| OCI홀딩스 | 2024 | DART_014 |
| 현대제철 | 2025 | DART_014 |
| KG스틸 | 2023 | DART_014 |
| 에코프로비엠 | 2021 | DART_014 |
| 한화솔루션 | 2022 | DART_014 |
| 두산로보틱스 | 2021·2022 | 해당 연도 사업보고서 미발견 |
| 로보스타 | 2025 | DART_014 |
| 에스비비테크 | 2021 | 해당 연도 사업보고서 미발견 |
| 뉴로메카 | 2021 | 해당 연도 사업보고서 미발견 |

현대위아 2023, KG모빌리티 2021, OCI홀딩스 2021은 ready 문단의 '사업의 개요' 절 제목을
자동 확인하지 못해 내부 통과 수량에서 제외했다. 원문/블록 해시는 정상이다.
이 제목 탐지 실패를 기존 승인 분석·사례의 의미 오류로 단정하거나 승인 취소하지 않았다.

감사 명령은 DB의 current·비철회·A001·2021~2025년을 기업코드/사업연도로 집계한다.
--manifest를 주면 해당 후보 기업·연도만 검사하고, 생략하면 DB 전체 범위다.
원문 SHA256, 현재 파서의 문단/표 SHA256, ready 문단, 사업 개요 절, 제품 절의 존재를 검사한다.
machine_usable은 이 기계적 검사와 종목코드 보유를 통과한 내부 수량이며 의미 승인이나 추천 정확도가 아니다.
제품 절의 표가 격리 상태일 수 있으므로 표 수치까지 검증·공개됐다는 뜻도 아니다.

UTF-8로 선언했지만 본문에 다른 인코딩 바이트가 있는 문서는 PARSER_UNSUPPORTED_ENCODING으로
거부됐다. 바이트를 삭제하거나 대체문자로 채우지 않고 원문과 실패 상태를 보존한다.
별도 business-xml-v3-cp949-v1 파서는 UTF-8 엄격 디코딩 실패 시 CP949 엄격 디코딩과
바이트 왕복 일치를 검사한다. 실제 원문이 CP949 계열인 표본을 확인한 뒤 추가했다.
XML 선언만 UTF-8로 정규화하여 기존 구조·문단 검사에 넘기며 원문 ZIP은 변경하지 않는다.
source_locator.parsing에 디코딩 방법과 source_encoding을 남긴다. 기존 v3 결과는 보존하고,
공개 active_parser_version이나 승인 상태를 변경하지 않는다. 재실행 시 동일 결과인지 비교한다.

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py parse_dart_report --receipt 20220321000650 --legacy-encoding
```

감사는 v3 블록이 있으면 이를 선택하고, 없을 때만 별도 인코딩 버전을 검사한다.
동일 보고서의 두 파서 결과를 두 보고서로 합산하지 않는다.

대량 수집은 CompanySnapshot·BusinessCase·CaseObservation·DocumentChunk를 승인하거나 생성하지 않는다.
AI 구조화/임베딩/답변 호출은 없으며 대량 파싱 건수와 추천/RAG 공개 근거 수량은 따로 보고한다.
기존 승인 사례와 회원 데이터는 보존한다.
최종 DB 전체의 활성 승인 기존 사업 분석 3건, 활성 승인 확장 사례 3건, 승인 관찰 6건,
RAG 공개 사례 3건을 확인했다. 584개 보고서 전체가 의미 승인·추천·RAG 공개됐다는 뜻은 아니다.

최종 원문·문단 감사는 후보 목록 및 DB 전체에 각각 실행했다. 키·원문·수집 결과는
Git 제외 data/processed/bulk-2026-12-17/ 및 data/raw/dart/에 보존한다.
후보별 최종 감사는 audit-target-final.json, 전체는 audit-final.json, CP949 복구는
legacy-reparse.json이다. 원래 수집 진행 기록은 data/processed/report-batches/ 아래에 남아 있다.

## 검증·남은 작업

- 계획 무호출, 중복 기업·연도 거부, 회사별 목록 캐시 재사용, 종목코드 불일치 차단,
  API 한도 즉시 중단·진행 보존, 완료/누락/실패 재개 동작을 테스트한다.
- 전체 백엔드 회귀 검사 231개 중 229개 통과·실제 외부 API 검사 2개 제외.
  이후 추가한 후보 대조 검사를 포함해 수집·인코딩 관련 검사 17개 통과.
  실제 대량 수집과 로컬 원문 재파싱은 위 자동 테스트와 별도로 실행했다.
- 로컬 수집 파일·DB는 clone에 포함되지 않는다. 팀원이 데이터를 얻으려면 같은 manifest 수집 또는
  별도 검증된 전달 bundle이 필요하다. 이번 문서만으로 fixture/loader 전달이 완료된 것은 아니다.
- 추천용 기존 사업 분석과 실제 확장·공급·매출 의미 검토, 팀원 독립 RAG 평가는 후속 작업이다.
