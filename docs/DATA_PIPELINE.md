# 데이터 수집·분석 파이프라인

승인 후 구현할 설계다. 이 문서의 Management Command는 **아직 존재하지 않으므로 실행하지 않는다**. 현재 실행 가능한 검증 scripts는 START_HERE.md에서 구분한다. 모델·무결성의 기준은 [ERD.md](ERD.md)다.

## 1. 흐름과 공개 단위

OpenDART → ZIP 원본 파일/보고서 메타데이터 → 블록 파싱·정제 → 구조화 초안 → 인용 검사 → 의미 승인 → 사례 연결/단계 관찰 → 목적별 임베딩 → 트랜잭션으로 활성화한다. DB 저장은 마지막 한 번만 하는 것이 아니라 단계별 메타데이터/초안을 저장하고 **승인된 완전한 세트만 공개**한다. 원문 다운로드·LLM 네트워크 호출 동안 DB transaction을 잡지 않는다.

초기에는 운영자 1명이 순차 Management Command를 실행한다. 호출 실패를 웹 사용자가 기다리게 하지 않는다. Redis/Celery/스케줄 서버/공개 수집 API는 없다. 사용자 RAG 질문의 임베딩·답변만 온라인 호출한다.

| 단계/예정 명령 | 입력 → 출력 | 실패·재실행·중복 처리 |
|---|---|---|
| `collect_companies` | corpCode ZIP, 선택 corp_code → Company 원장/개황 | 이름 동명이면 검토. corp_code upsert. profile_fetched_at 기록. 원장 캐시 재사용 |
| `collect_reports --company … --years … --as-of …` | 회사/사업연도/접수일 상한 → 전체 N 목록+최종 Y 교차검증, BusinessReport/ZIP | 페이지 끝까지 조회, report_nm/결산기간으로 사업연도 확인. receipt unique. strict 과거 평가에 필요한 이전 버전도 수집 |
| `parse_reports --receipt …` | 원본 ZIP/hash/파서 버전 → SourceBlock 세트 | ZIP 크기·경로·XML 외부 접근 제한, 보정 로그. 0블록/표 손상/잔여 오류는 quarantine. 같은 hash/파서면 skip |
| `extract_snapshots --receipt …` | 제품·사업·기술 표 포함 블록/스키마 → Snapshot pending | bounded 섹션 입력, source ID enum. raw JSON/usage를 로컬 manifest에 저장. 동일 processing_key면 skip |
| `validate_extractions --snapshot …` | 초안+원문 → machine_valid 또는 review_required/rejected | 스키마·ID·offset·부분문자열·metadata 검사. 기계 통과=의미 승인 아님. 잘못된 근거를 임의 수정하지 않음 |
| `review_extractions --snapshot … --decision …` | 운영자 원문 대조 → approved/rejected+사유/검토자 | 본사/그룹, 사실/계획, 사건/공시 연도, 표 단위 검토. 승인 없으면 추천/사례 분석에서 제외 |
| `build_cases --company …` | 승인 facts+연도별 근거 → Case/Observation 후보 | 같은 case_key로 연결, 같은 event_key를 반복 신규 진입으로 세지 않음. 자동 연결 불확실하면 review_required |
| `review_cases --case …` | 사례·관찰·원문 → 승인 단계 이력 | 신규성·기술 인접성·수주/양산/매출 구분. 그룹사업 자동 귀속 금지 |
| `build_embeddings --purpose snapshot|rag --receipt …` | 승인 feature_text 또는 source spans → 벡터 세트 | 모델/차원/input hash 검사. 바뀐 항목만 재생성, 두 목적 별도. 실패 세트는 비활성 |
| `publish_analysis --receipt …` | 승인 snapshot·ready 블록·완성된 벡터/청크 → ready 활성 세트 | 짧은 atomic 전환. 일부 실패면 기존 세트를 보존. 정정 미처리면 API data_pending |

명령 인자의 회사는 화면명 대신 corp_code 또는 내부 PK를 명시하고 혼용하지 않는다. 실제 구현 시 `--company-code`로 통일할 예정이며 위 표의 …는 설명용이다. 명령마다 `--dry-run`, 선택 범위, `--limit`, `--resume`를 기본 설계에 포함한다. `--force`는 기존 데이터 삭제가 아니라 새로운 처리 버전을 만들도록 한다.

## 2. 원본·manifest·실패 처리

디렉터리 예: `data/raw/dart/{corp_code}/{receipt}/{sha256}.zip`, `data/processed/runs/{run_id}/manifest.json`. 이는 향후 경로이며 기존 dart_validation/ai_validation 파일을 옮기거나 삭제하지 않는다. manifest는 source receipt/hash, parser/prompt/schema/LLM/embedding/chunking/algorithm 버전, 단계 상태, 실행일, 호출 수, usage, 안전 오류 코드, 다음 재실행 범위를 담는다. 인증키·인증 URL·raw 예외문을 담지 않는다.

수집 timeout/일시 HTTP 5xx는 최대 3회 지수 대기. OpenDART 020, GMS 401/403/429·크레딧 부족은 즉시 중단하고 재실행 범위를 출력한다. 013/014는 미존재/누락 상태로 기록한다. GMS의 불명확한 통신 끊김은 요청이 과금됐을 수 있어 자동 반복하지 않고 manifest로 확인한다. 구조화 형식/인용 재시도는 원인을 기록하고 최대 1회, 계속 실패하면 검토 대기다. 공급자 한도·가격을 추측해 자동 확장하지 않는다.

원문은 byte hash로 중복 확인한다. JSON/블록은 임시 파일 생성 후 원자적 rename, DB 변경은 단계별 atomic transaction이다. 같은 receipt·processing_key에 대한 동시 실행은 운영자 직렬 실행 원칙+DB unique/행 잠금으로 막는다. 수백 단계의 범용 Job 프레임워크를 도입하지 않는다.

## 3. 파싱·특징·의미 검토

검증에서 엄격 XML 파싱이 15건 모두 실패했고, 일반 꺾쇠 텍스트와 bare `&` 보정 후 추출이 가능했다. 알려진 DART 태그 목록/보정 횟수/잔여 parser 오류를 기록한다. 원본은 그대로 보존한다. 새 태그를 조용히 텍스트로 바꾸고 성공 처리하지 않고 샘플 원문을 검토한다. 문서명으로 사업보고서 본문을 고르고 감사보고서 첨부를 섞지 않는다.

표는 제품명·기술·생산 수량의 핵심 입력이다. headers/rowspan/colspan/unit/notes를 보존하고 정제 후보를 만든다. 가격 산출 기준·회사 공통 서식·거시 전망을 제품 역량으로 쓰지 않는다. LLM에 보낸 정확한 블록/구절 범위를 남기고 누락 범위를 표시한다.

검토자는 미검증 ‘보유 기술’, 이미 영위하는 사업의 신규 판정, 과거 합병을 현재 사업화로 해석하는 오류, 자회사 매출 귀속, 예정일 경과를 실현으로 취급하는 오류를 확인한다. unknown/null은 빈 근거를 채워 추측하지 않는다. 추천 입력은 승인 사실만, RAG는 정상 파싱된 공시 원문만 사용하며 둘의 승인은 별개다.

## 4. 정정과 시점 재현

현재 화면용 활성본은 N/Y 목록과 동일 논리 그룹 확인 후 선택한다. 정정 원문·사례·벡터를 덮어쓰지 않고 새 문서 버전을 만든다. 수정본 공개 전에 있었던 사실을 평가하려면 그 시점의 원문이 필요하다. 현재 보유한 최종 15건만으로 모든 과거 cutoff를 지원할 수 없다.

과거 본문이 없으면 `historical_version_missing`을 반환한다. 엄격 모드에서 최신 정정본으로 대체해 점수를 계산하지 않는다. 정정 diff의 가격·범위 변경은 restatement이며 자동 신규사업이 아니다. 청크·스냅샷·관찰에 원문 버전이 달라지는 영향 범위를 재생성한다.

## 5. 팀원별 동일한 개발 데이터

로컬 Docker Volume은 공유 DB가 아니며 자동 동기화되지 않는다. 원문·API 응답·현재 검증 벡터는 Git 제외 상태라 clone만 하면 따라오지 않는다. 재현용 데이터 전달은 다음 두 모드로 설계한다.

| 모드 | 목적 | 입력과 재현 |
|---|---|---|
| demo-v1(우선 구현) | 무료·빠른 화면/API 개발 | 검토한 소수 기업·보고서·짧은 원문 블록·사례·임베딩을 sanitize한 seed bundle + SHA-256 manifest. 키/사용자/세션/DB 암호/원문 ZIP 제외 |
| live | 수집·AI 실제 학습 | 각자 키로 지정 corp_code/연도/receipt를 수집. 원문 해시·버전을 맞추고 명령으로 적재. 새 LLM 호출은 비결정적이라 출력까지 동일하다고 보장하지 않음 |

예정 명령 `load_demo --manifest data/samples/demo-v1/manifest.json`은 미구현이다. 이 문서 작성만으로 demo 파일이 생기지 않았다. 승인 후 최소 공통 데이터 MR에서 구현한다. PK는 upsert 결과가 달라질 수 있어 manifest는 corp_code/rcept_no/case_key를 사용한다. 데이터·모델·차원·text hash 불일치면 중단하고, 기존 행이나 Volume을 삭제하지 않는다. 재실행하면 created/updated/skipped/rejected 개수와 기준 해시를 보여 준다.

demo에 벡터를 포함할 경우 모델·1536차원·입력 해시와 승인 상태를 고정하고 동일 벡터는 양쪽에서 그대로 사용한다. 근거 의미를 아직 검토하지 않은 13개 기계 통과 문서를 ‘승인 완료’ seed로 자동 배포하지 않는다. 각자 사용자/관리자 계정은 로컬에서 만든다. 원문 전체가 필요하면 Git 대신 합의한 팀 전용 저장 위치에서 해시와 함께 전달한다(위치 미정).

## 6. 완료 기준

1개 기업×2개 연도에 대해 수집→파싱→구조화→검사→승인→사례→두 목적 임베딩→공개까지 반복 가능해야 한다. 같은 입력으로 재실행해 행/사례가 늘지 않아야 한다. XML 공격·정정·API 제한·불일치 인용·부분 임베딩 실패 후 재개·과거 원문 누락을 테스트한다. 전체 80건 확대는 이 작은 수직 흐름과 비용 확인 후 진행하며 MVP 착수의 선행 조건으로 삼지 않는다.

## v2: 120개 상장기업·5개년 확대 계획

2026-12-10 승인: 국내 상장기업 120개·2021~2025년 600건 수집, 유효 핵심 데이터 500건 이상 목표다. 위 80건 언급은 이전 확대 계획이며 v2로 대체한다. 실제 검증은 5개사·15건이다. 500개 인정 단위/유효 조건은 강사 확인 전 미정이다. 내부 집계 후보는 출처 식별·원문 확보·필수 본문 파싱·중복 검사를 통과한 논리 보고서이며 공식 인정이나 의미 승인과 다르다.

산업 초기 배분은 자동차/운송, 전기전자, 반도체, 기계/장비, 화학/소재, 금속/철강, 이차전지/에너지, 로봇/자동화, 바이오/의료기기, 식품/소비재, 섬유/패션, IT/소프트웨어 각 10개다. 한 기업의 주 분류는 하나, 보조 태그는 복수 허용한다. 실제 업종코드·사업 내용·상장 여부·5개년 가용성으로 조정한다. 120개사 목록은 아직 확정/수집하지 않았다. 기존 비상장 검증 기업은 실험으로 보존하되 최종 120개 상장기업 집계에는 포함하지 않는다. 추천은 동일 산업으로 제한하지 않는다.

| 확대 | 게이트 |
|---|---|
| 10개사 | 여러 길이/산업의 원문·표·구조화·토큰/시간/크레딧 측정 |
| 20개사 | 업종별 표현·주체·표 단위·정정 오류 검토 |
| 50개사 | 재개·누락·중복·검색 품질·비용 추정 갱신 |
| 120개사 | 논리 수량·준비 상태·500건 목표 검수·미달 명시 |

기업 수, 논리 보고서 수, 정정 버전 수, 원문 확보, 파싱 성공, 구조화 기계 통과, 의미 검수 완료, 추천 가능, RAG 검색 가능을 각각 기록한다. 기업은 corp_code, 논리 보고서는 (company,fiscal_year,A001), 버전은 rcept_no로 집계한다. 청크/임베딩/정정 중복으로 부풀리지 않는다. 600→500의 산술 기준은 83.3%이며 실제 확보율 예측이 아니다. 누락 시 산업 배분 조정/대체 목록은 근거와 함께 팀 합의한다.

fixture는 data/samples/demo-v2의 JSON·manifest·검토된 짧은 원문/벡터로 계획한다(아직 미생성). 자연키 매핑·FK 순서·해시·모델/1536·승인 상태를 검사하고 created/updated/skipped/rejected를 보고하는 loader로 기존 데이터 삭제 없이 적재한다. 원문 ZIP·키·사용자·세션은 제외한다. Django dumpdata/loaddata만으로 재실행 upsert가 보장된다고 쓰지 않는다.

수집은 운영자 한 명의 관리 명령으로 D5 작은 수직 흐름 이후 병행한다. 기계 실행·대기와 검수/개발 인력 시간을 나누어 기록한다. 전체 600건 의미 승인 완료·14일 처리 가능을 보장하지 않는다. 토큰/요청/재시도/크레딧·처리시간은 실제 표본으로 추정하고 확대 때 갱신한다. 공개/비공개 데이터 범위·이용 조건은 제출 전에 확인한다.

OpenDART 원문/개황/목록의 기능은 공식 소개·가이드, 무료 원칙·키 공유 제한은 이용약관을 확인한다. 자료 활용과 원문 ZIP 재배포 허용을 동일시하지 않는다. 목록 N/Y·모든 페이지·정정 논리 그룹 교차 확인, 013/014 누락·020 즉시 중단, 일시 장애 제한 재시도 원칙을 유지한다. 출처: https://opendart.fss.or.kr/intro/main.do · https://opendart.fss.or.kr/intro/terms.do · https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019001
