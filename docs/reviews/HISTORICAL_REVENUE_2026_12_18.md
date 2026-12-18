# 과거 사업별 매출 선별 추가

2026-12-18. 최신 자료가 없으면 과거 자료도 활용하자는 사용자 요청에 따라 기존 수집 원문을 검토했다.
API는 원래 2021–2025년 승인 자료를 반환했다. 빈 기업은 최신 연도 필터 때문이 아니라 별도 매출 구조가 미등록된 상태였다.

## 추가한 공개 자료

| 기업 | 매출 기간 | 부문별 공시값 (억원) | 공시 비중 |
| --- | --- | --- | --- |
| 삼성중공업 | 2023년 | 조선해양 72,457 / 토건 7,637 | 90.5% / 9.5% |
| 삼성중공업 | 2024년 | 조선해양 91,224 / 토건 7,807 | 92.1% / 7.9% |
| 삼성SDI | 2024년 | 에너지솔루션 156,912 / 전자재료 9,010 | 95% / 5% |

출처: [삼성중공업 2023](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20240315000850),
[삼성중공업 2024](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20250319000397),
[삼성SDI 2024](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20250311001275).

세 자료 모두 연결 기준이다. 삼성SDI 전자재료 매출은 편광필름 사업을 제외한 범위다.
15조 6,912억원을 156,912억원으로 단위 변환했다. 해당 수치를 ESS 전용 매출로 해석하지 않는다.
원본 재무제표의 연결 재무제표 문구에서 한국채택국제회계기준도 별도로 확인했다.

공시 ZIP SHA-256, 사업 내용 재파싱 결과, ready 문단 해시, 인용, 기간·연결 범위·금액·비중을 직접 대조했다.
삼성SDI의 인접 매출 표와 주석의 대응도 보조 확인했지만 격리 표 자체를 공개 근거로 승격하지 않았다.
억원 단위 값은 보수적으로 approximate, coverage는 partial로 저장했다. 총매출·비율을 재계산하지 않았고
서로 다른 연도의 부문 연결과 신사업 인과 효과는 승인하지 않았다. 비교 키와 사례 연결은 비워두었다.

사용자 요청 범위에서 어시스턴트가 출처를 대조한 선별 검토다. 독립된 사람의 회계 검토나 보고서 전체 승인이 아니다.
`reviewed_by`는 추정하지 않았으며 적용 감사 파일에 방법·한계를 기록했다.
기존 두산퓨얼셀 2025년 승인 1건은 유지했고 현대자동차 검토 대기 2건은 그대로 보존했다.
개발 DB의 공개 매출 구조는 총 4건, 3개 기업이다. 특허·산업 자료는 이번에 추가 수집하지 않았다.

## 코드와 화면

- `review_historical_revenue`: 검토 완료 manifest를 받는 제한된 관리 명령이다.
  기본값은 저장 없는 출처 대조이며 `--apply`만 백업 후 트랜잭션으로 선별 승인한다.
  미확인 보고서·다른 파서·원문/인용 불일치를 거부한다. 같은 기준의 기존 값을 덮어쓰지 않는다.
  이 명령이 금액 의미를 자동으로 검토해 주는 것은 아니며, 원문·수치·회계 범위를 먼저 검토한 manifest만 사용한다.
- `CompanyRevenue.vue`: 가장 최근 매출 기간부터 표시한다.
  선택한 보고서 연도와 매출 자료 연도가 다르면 별도 연도의 검증 자료임을 명시한다.
  각 매출 자료의 실제 기간·출처를 유지하고, 인용과 집계 범위도 펼쳐 확인할 수 있다.
- 새 API, DB 스키마, 라이브러리, 외부 AI 호출은 없다.

## 재현

원문·DB는 Git으로 공유하지 않는다. 팀원은 동일 공시를 수집·파싱한 뒤 선별 명령을 실행한다.
수집 대상의 접수번호나 원문 해시가 달라지면 기존 검토를 그대로 적용하지 않는다.

```text
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample --sources docs/data/historical_revenue_sources_2026_12_18.json
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample --sources docs/data/historical_revenue_sources_2026_12_18.json --collect
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/historical_revenue_2026_12_18.json
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/historical_revenue_2026_12_18.json --apply
```

로컬 이전 값 백업과 적용 감사 파일: Git 제외 `data/processed/historical-revenue/`.

## 검증 결과

- 새 명령·기존 매출 관련 Django 테스트 16개 통과(격리 SQLite). 실제 개발 PostgreSQL API 노출도 확인했다.
- 기본 실행 DB 미변경, 인용/해시/음수 거부, 기존 승인값 미덮어쓰기, 원문 변조 거부를 확인했다.
- 실제 적용 3건 및 재적용 `created=false` 3건으로 중복 방지를 확인했다.
- Vue 프로덕션 빌드 통과. 1365/390/320px에서 두 기업의 실제 API 응답으로 연도 구분,
  최신순 정렬, 금액·공시 비중·집계 범위 인용과 가로 넘침 없음을 확인했다.
  메인·검색·비회원 보고서·필터·오류 후 재시도 회귀 검사도 통과했다.
- 외부 AI 호출 0회. 팀원 환경의 독립 검증과 실제 원격 배포는 수행하지 않았다.

코드·검토 manifest·기록은 `feature/company-detail-clarity`의 커밋·푸시 범위다.
원격 develop 반영과 팀원 DB 재현은 별도 단계다.
