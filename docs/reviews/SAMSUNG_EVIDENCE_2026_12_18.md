# 삼성전자 매출·특허·산업 근거 연결

2026-12-18. 삼성전자 등 탐색 기업의 매출·특허·산업 영역이 비어 있다는 사용자 요청을 처리했다.
원인은 원문 보고서 수집과 별도 근거 추출·등록의 범위 차이였다.

## 실제 반영

| 기업 | 부문별 매출 | 특허 후보 | 산업 시계열 |
| --- | --- | --- | --- |
| 삼성전자 | 2023·2024년 각 4개 부문 | 3개 | 전자 제조업·반도체 제조업 각 2019–2025년 7개 값 |
| SK하이닉스 | 이번에 매출 구조를 추가하지 않음 | 3개 | 전자 제조업·반도체 제조업 각 2019–2025년 7개 값 |

삼성전자 매출은 [2023년 보고서](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20240312000736),
[2024년 보고서](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20250311001085)의 원문 ZIP·해시·재파싱을 대조했다.
원본 연결재무제표에서 K-IFRS를 확인했다. DX·DS·SDC·Harman의 매출을 억원으로 단위 변환해 보존했다.
보수적으로 approximate/partial로 저장하고 회사 총매출·계산 비중·주력 사업·연도간 증감률은 만들지 않았다.

**부문 간 내부거래 포함:** 부문 매출과 비중을 단순 합산해 회사 전체 매출로 해석할 수 없다.
원본 표와 주석에서 이를 확인했지만 격리 표를 공개 근거로 승격하지 않았다.
화면에 해당 분류의 합산 주의를 추가했다.
2024년 Harman 비중은 원문 문단 4.7%, 표 4.8%로 불일치하므로 null로 보류했다.
금액 142,749억원은 일치한다. 원문을 임의로 수정하거나 비중을 재계산하지 않았다.
[삼성전자 공식 연간 실적 설명](https://images.samsung.com/is/content/samsung/assets/global/ir/docs/2024_4Q_conference_eng.pdf)도 부문 간 매출 포함을 안내한다.

매출 선별은 사용자 요청에 따른 어시스턴트 출처 대조이며 독립된 사람의 회계 검토나 보고서 전체 승인이 아니다.
`reviewed_by`는 추정하지 않았고 기존 승인값·검토 대기값은 보존했다.
현재 개발 DB 공개 매출 구조는 총 6건, 4개 기업이다.

## 특허와 산업 자료

기존 KIPRIS 검색·서지상세 API로 실제 조회했다. 삼성전자 표본 3개는 공개일 2026-12-17,
출원인은 삼성전자주식회사(출원인 번호 119981042713)로 반환되었다.
SK하이닉스 표본 3개도 회사명과 식별번호를 표시한다. 동일 법인·권리 검토를 완료했다고 단정하지 않으며
모두 CANDIDATE, score_eligible=false를 유지했다. 주소·발명자·대리인 정보는 저장하지 않는다.

KOSIS 공식 표 `DT_1F02001`, 기관 101, 항목 T10, 지역 00의 실제 2024년 전체 분류 응답에서
`C26`(전자 부품 컴퓨터 영상 음향 및 통신장비 제조업)과 `C261`(반도체 제조업)을 확인했다.
그 후 각 분류의 2019–2025년 연간 시계열을 기존 검증기로 조회·저장했다. 단위는 2020=100이다.
조회된 2025년 값은 각각 147.2와 180.6이다. 지수는 산업의 생산활동 수준이며 기업 매출·시장 매출 규모가 아니다.
현재 개정값을 과거 시점에 공개된 자료로 간주하지 않는다.

API 허용 scope에 두 분류를 추가했다. 관리 명령은 명시적 지표 선택과 특허만 수집하는 옵션을 지원한다.
기존 기본 범위를 넓혀 모든 회사에 새 통계를 자동 부착하지 않는다. 새 외부 데이터 서비스나 의존성·DB 스키마는 추가하지 않았다.

## 재현

개발 DB와 외부 API 응답은 Git에 포함하지 않는다. 팀원은 원문 수집·선별과 API 수집을 각각 실행한다.
특허의 최신 공개 표본과 통계 개정값은 재실행 시 달라질 수 있다.

```text
.\backend\.venv\Scripts\python.exe backend/manage.py collect_reviewed_sample --sources docs/data/samsung_revenue_sources_2026_12_18.json --collect
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/samsung_revenue_2026_12_18.json
.\backend\.venv\Scripts\python.exe backend/manage.py review_historical_revenue --manifest docs/data/samsung_revenue_2026_12_18.json --apply
.\backend\.venv\Scripts\python.exe backend/manage.py collect_company_evidence --corp-codes 00126380 00164779 --patent-limit 3 --statistics-scopes electronics_manufacturing semiconductor_manufacturing
```

## 검증

- 관련 Django 테스트 31개 통과: 산업 코드 혼동 거부, 타 기업 자료 미노출, 명시한 지표만 수집,
  특허 단독 수집, 기존 근거 해시·기준일 보호와 매출 선별·미덮어쓰기 검사.
- 실제 개발 DB의 삼성전자 공개 GET에서 매출 2건·특허 후보 3개·산업 시계열 2종을 확인했다.
- 프로덕션 빌드 통과. 1365/390/320px에서 삼성전자 2개년, 내부거래 주의,
  Harman 비중 보류, 원문, 특허 3개와 산업지표 2종을 확인했다.
- SK하이닉스도 모바일에서 특허 3개·산업지표 2종을 확인했다. 메인·검색·다른 기업 매출 회귀 검사 통과.
- 페이지 JavaScript 오류·가로 넘침·GMS 호출 0건. 실제 KIPRIS·KOSIS 조회는 수행했다.
  팀원 환경 독립 검증·원격 배포는 수행하지 않았다.

코드·검토 manifest·기록은 `feature/company-detail-clarity`의 커밋·푸시 범위다.
원격 develop 반영과 팀원 DB 재현은 별도 단계다.
