# 팀원 환경 재현과 독립 검토

현재 시연 DB 백업을 받았다면 [팀원 데이터 복원 안내](TEAM_DATA_RESTORE.md)를 먼저 따른다. DART 기업 등록·직접 비교·연간 실적·AI 전략 UI에 필요한 코드와 백업의 범위, 새 DB 복원 절차를 기록했다.

2026-12-17 / KAN-10. 데이터 수집·선별·검색 인용 보완은 구현했으며,
**팀원 본인의 독립 평가는 아직 수행되지 않았다.** 아래 실행 자료와 빈 평가표를 준비했다.
개발자가 같은 환경에서 재실행한 결과를 다른 사람의 평가로 표시하지 않는다.

## 1. 선별 자료만 재현

기존 데이터·근거 변경과 민트 애니메이션은 develop의 `5d7d927`까지 병합된 상태를 확인했다.
2026-12-18 후속 작업은 `feature/company-detail-clarity` 브랜치다. 해당 MR이 병합되기 전에는
이 브랜치의 코드를 확인한다. 기존 로컬 변경을 보존하는 [Git 안내](COMMIT_CONVENTION.md)와
[실행 안내](LOCAL_SETUP.md)에 따라 DB·가상환경·개인 .env를 준비한다.
원문·DB·API 키·벡터는 Git에 포함하지 않는다.

### 2026-12-18 추가 자료 재현

아래 명령은 기존 13건 선별 자료 재현에 추가한다. DB·DART/KIPRIS/KOSIS 개인 환경을 먼저 준비한다.
기본 실행은 수집/승인 계획이며 `--collect`와 `--apply`만 실제 저장한다. 새 migration은 없다.

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample --sources docs/data/historical_revenue_sources_2026_12_18.json --collect
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/historical_revenue_2026_12_18.json
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/historical_revenue_2026_12_18.json --apply
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample --sources docs/data/samsung_revenue_sources_2026_12_18.json --collect
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/samsung_revenue_2026_12_18.json
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/samsung_revenue_2026_12_18.json --apply
.\backend\.venv\Scripts\python.exe backend/manage.py collect_company_evidence --corp-codes 00126380 00164779 --patent-limit 3 --statistics-scopes electronics_manufacturing semiconductor_manufacturing
```

접수번호·원문 해시가 다르면 승인을 중단하고 원문을 다시 검토한다. 최신 특허 표본과 통계 개정값은
재실행 시 달라질 수 있다. 삼성전자 매출은 내부거래 포함이며 Harman의 2024년 비중은 불일치로 보류했다.
DB가 공유되지 않으므로 코드만 받은 뒤 자료가 채워졌다고 가정하지 않는다.

전체 584개 보고서를 다시 받을 필요 없이 [공개 원문 목록](data/team_review_sources_2026_12_17.json)의
**13개 보고서**만 수집하면 현재 선별 manifest를 재현할 수 있다.

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
# 새 환경에서 적용 대기 migration을 확인한 뒤 실행
.\backend\.venv\Scripts\python.exe backend/manage.py migrate

# 아래 기본 명령은 계획만 표시하며 API 호출 없음
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample
# 개인 DART 키로 누락 원문 수집, 기존 원문은 해시 대조 후 재사용
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample --collect

# 7개 기존 사업 분석·7개 사례·1개 매출 구조의 원문 대조 계획
.\backend\.venv\Scripts\python.exe backend/manage.py review_selected_evidence --manifest docs/data/reviewed_evidence_2026_12_17.json
# 검토된 manifest 저장 및 개인 GMS 계정으로 필요한 기존 사업 임베딩 생성
.\backend\.venv\Scripts\python.exe backend/manage.py review_selected_evidence --manifest docs/data/reviewed_evidence_2026_12_17.json --apply
```

--collect는 AI 호출·공개 승인 없이 원문과 파싱 결과만 저장한다. 기준일 2026-12-17의
예상 접수번호·ZIP 해시와 다르면 중단한다. 다른 정정본을 강제로 승인하거나 로컬 파일을 삭제하지 않는다.
원문 API가 바뀐 파일을 반환하면 근거를 재검토한다. --apply는 이번에 직접 선별한 manifest에만 사용한다.
같은 모델·특징 문장인 승인 공개 벡터가 있으면 재사용하고, 없으면 최대 7회 임베딩을 호출한다.
계정의 실제 모델 지원과 1,536차원을 응답으로 확인하며 청구 금액은 계정에서 확인해야 한다.

새 DB에는 이 manifest의 **기존 사업 분석 7건·사례 7건**이 추가된다.
기존 검증 자료가 있는 개발 DB의 전체 수량은 분석 10건·공개 사례 10건이다.
두 환경의 총 건수가 다르다는 이유만으로 수집 실패로 판정하지 않는다.
기존 회원·키·검토자 계정이나 팀원의 Django 사용자 PK를 복사하지 않는다.

## 2. 추천 → 근거 확인 → RAG

1. 본인 환경에서 회원가입·로그인하고 실제 보유 사업·제품·역량을 입력한다.
   미보유 역량이나 관심사를 현재 기술로 입력하지 않는다.
2. 회사 특징 분석 안내·전송 동의를 확인한 뒤 실행한다. 개인 분석은 본인 계정에 새로 생성한다.
3. 과거 비교연도에 2023년을 포함해 추천을 실행한다. 후보와 단순 참고자료,
   자사 신규성 unknown 및 유사도와 성공 확률의 차이를 확인한다.
4. 사례 근거를 펼쳐 기업·보고서 연도·사건 시점·제품·공시 주체를 원문과 대조한다.
5. 같은 사례·연도를 선택해 RAG 질문을 실행하고 표시된 인용 및 원문 링크를 확인한다.
   추천 결과에 없는 사례도 RAG 자료 목록에서 직접 선택할 수 있다.

기존 사업과 적합성이 낮은 사례가 상위에 오르거나 근거가 부족하면 그대로 기록한다.
스맥 2023년 장비 공급은 이미 비교연도에 있던 사실이므로 2023년 이후 신규 사건 후보에 없어야 한다.
대주전자재료의 2018년 공급과 스맥의 2019년 IIoT 상용화도 후속 신규 진출로 세지 않는다.
효성의 상용화는 날짜·고객이 확인된 양산/납품으로 바꾸지 않는다.

## 3. 빈 평가표 사용

[독립 평가표](data/independent_review_questions.csv)의 답변·확인·결과·사유 열은 비워 두었다.
평가자는 개발 실측 답변 파일을 먼저 보지 않고 질문과 본인 환경의 실제 응답을 기록한다.
평가용 복사본과 응답·스크린샷은 data/processed/team-review/ 같은 Git 제외 경로에 저장한다.
질문/자료의 PK는 환경마다 다를 수 있으므로 case_key·회사명·연도로 자료를 찾는다.

- source_checked: 표시된 정확 인용과 원문 위치/URL이 맞는가?
- scope_checked: 다른 회사·자회사·회사 전체 실적을 해당 제품 실적으로 옮기지 않았는가?
- date_checked: 보고서 연도·접수일·사건일·계획 시점을 구분했는가?
- stage_checked: 계획·수주·상용화·양산·납품·실제 매출을 구분했는가?
- number_checked: 단위·영업손실 부호·반올림·제품 귀속이 맞는가?
- result: pass/fail/unknown. reason에는 원문과 다른 문장을 구체적으로 기록한다.

해당하지 않는 항목은 n/a로 적는다. '확인 불가'가 적절한 질문에서 답을 유보하면 오류로 세지 않는다.
정확 인용이 있어도 주장 전체를 지지하지 못하면 fail이며, 문장 단위로 검토한다.
추가로 본인이 만든 질문 2개 이상과 본인 사업에 적합하지 않은 추천 사례도 기록한다.
결과가 돌아온 후 오류 유형별로 수정하고 같은 질문과 별도의 새 질문을 모두 재검사한다.

## 4. 이번 개발 환경에서 확인한 결과

- 선별 원문 13개 모두 기존 파일 해시 대조·재파싱 성공. 추가 수집·AI 호출 0회.
- 스맥의 2023년 웨이퍼 칩 폴리셔 공급을 사례로 추가. 고객 실명·제품 매출은 확인 불가.
- 해당 사례를 2023년 이후 신규 사건 후보에서 제외하는 검사를 통과했다.
- 선별 사례 추가 시 동일한 승인 공개 회사 벡터를 재사용해 임베딩 추가 호출 0회.
- 관련 자동 검사는 새 환경 분기 모의, 무호출 계획, 중복 원문 거부, 해시/경로 검사 및 벡터 재사용을 포함한다.
- 스맥 추가 RAG 질문 3건에서 공급 제품은 근거와 함께 답했고 고객 실명·제품 매출은
  확인 불가로 답했다. 공급사 선정과 납품 완료도 구분했다. 첫 문항 평가와 별도 실제 생성 3회다.
- 최종 전체 백엔드 검사 257개: 255개 통과·실제 외부 API 검사 2개 제외.
  Django check와 migration 계획 확인도 통과했고 적용 대기 migration은 없었다.

이는 현재 개발자의 검증이며 팀원의 실제 PC·로그인·브라우저·독립 적합도 평가 결과가 아니다.
대량 수집 결과는 [584건 확보 기록](reviews/BULK_REPORT_COLLECTION.md),
첫 선별·답변 검증은 [기존 기록](reviews/SELECTED_EVIDENCE_EXPANSION.md)을 참고한다.
