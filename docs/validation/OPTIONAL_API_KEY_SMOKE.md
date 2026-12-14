# KIPRIS Plus·KOSIS 키 연결 확인

2026-12-15. 사용자 추가 키를 루트 `.env`에서 읽어 작은 표본을 조회했다. 키 값·전체 인증 URL·오류 원문·개인정보를 출력하거나 Git에 저장하지 않았다. 사용자가 추가한 `.env.example`의 빈 변수는 유지했다.

| 서비스 | 실제 확인 | 판정 |
|---|---|---|
| KIPRIS Plus | HTTP 200, successYN=Y, resultCode=00, 명칭 필드 존재, 요청 출원번호와 응답의 숫자 정규화 값 일치 | 제공된 키로 서지상세 조회 성공 |
| KOSIS | HTTP 200, 정상 JSON 1행. 기관 101, 표 DT_2KI2026_S, 항목 T40 출하액, 제조업 C·대구 22·규모 소계 0, 2020년, 백만원 | 제공된 키로 지정 통계 조회 성공 |

## 확인한 호출 계약

- [KIPRIS 공식 상품·명세](https://plus.kipris.or.kr/portal/popup/service/DBII_000000000000001/view.do) 및 [공식 문의의 기존 호출 예시](https://plus.kipris.or.kr/portal/bbs/view_Hdesk.do?bbsId=B0000019&delCode=0&edate=&hd_rcptno=20161226144824&menuNo=210131&mypage=0&pageIndex=407&replyAt=&sdate=&searchCnd=&searchWrd=&section=&useAt=&viewType=)로 경로를 확인한 후 HTTPS 실제 응답을 검증했다. 경로는 `https://plus.kipris.or.kr/kipo-api/kipi/patUtiModInfoSearchSevice/getBibliographyDetailInfoSearch`, 입력은 `applicationNumber`, 키 인자는 `ServiceKey`다. 경로의 Sevice 철자를 임의로 Service로 바꾸지 않는다. 공식 예시 출원번호 1020050050026을 사용했다.
- [KOSIS 공식 통계자료 가이드](https://kosis.kr/openapi/devGuide/devGuide_0201List.do)의 `https://kosis.kr/openapi/Param/statisticsParameterData.do`와 키 인자 `apiKey`를 사용했다. 표·항목·분류는 앞서 실제 공식 화면에서 확인한 코드다.

## 과정에서 확인한 문제

1. 첫 KOSIS 응답은 HTTP 200이지만 엄격 JSON 파싱에 실패했다. 공식 예제의 `format=json&jsonVD=Y`를 명시해 수동 재확인한 뒤 JSON 1행을 받았다. HTTP 성공만으로 데이터 조회 성공을 판정하지 않는다.
2. 첫 KIPRIS 비교에서 출원번호 문자열이 요청의 숫자 형식과 달랐다. 구분기호를 제거한 13자리 숫자로 비교하니 요청과 일치했다. 번호가 다른 문서를 성공으로 수용하지 않도록 실제 일치를 확인했다.
3. KOSIS 요청은 화면에서 관측한 F 주기로 지정했으나 응답 PRD_SE는 A였다. 응답의 주기와 기간을 실제로 검증해야 하며 요청이 그대로 적용됐다고 단정하지 않는다. 해당 표는 공개 화면상 2020 단일 시점으로, 이번 성공을 연속 연간 성장률 계산 가능으로 해석하지 않는다.

최초 요청과 수동 확인을 합쳐 서비스별 2회씩 호출했다. 자동 재시도·대량 수집·DB 저장·임베딩·추천 점수 반영·GMS 호출·유료 상품 신청은 하지 않았다. 키 조회 성공은 모든 오퍼레이션 권한이나 무료 이용 범위를 보장하지 않는다. 특정 기업의 특허 매핑도 아직 검증하지 않았다.

자격증명 없는 최종 요약은 로컬 `data/processed/optional-api-smoke-summary.json`에 저장했다. 원문 서지 응답이나 인증 요청 객체는 저장하지 않았다. 후속 작업은 기업의 VERIFIED 출원인 매핑과 대상 산업의 비교 가능한 연속 시계열 선택이다.
