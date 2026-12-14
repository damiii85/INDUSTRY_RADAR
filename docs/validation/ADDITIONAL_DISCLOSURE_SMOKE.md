# DART 추가 수집 간단 검증

2026-12-15 / KAN-10. 오늘 범위는 원문·정형 응답 수집과 출처·해시 확인이다. 추가 원문 파싱·AI 분석·공개 승인·추천 반영은 수행하지 않았다.

## 실행 결과

| 항목 | 결과 |
|---|---|
| 현대모비스 2025년 전체 유형·정정 포함 목록 | 107건, 2페이지 |
| 1분기 2025.03 | 20250515001982, ZIP 저장·XML 존재 확인 |
| 반기 2025.06 | 20250814004056, ZIP 저장·XML 존재 확인 |
| 3분기 2025.09 | 20251114002729, ZIP 저장·XML 존재 확인 |
| 영업양도 정형 API | status 013, 조회 결과 0건. 실패나 사업 성공으로 해석하지 않음 |
| 출처 무결성 | 목록 JSON·원문 ZIP 3개·정형 JSON의 SHA-256 5개 모두 저장값과 일치 |
| 현대위아 추가 탐색 | 2025년 목록 76건. 이번 영업양수/양도·시설투자·공급계약 제목 조건 일치 0건. 회사에 해당 사건이 없다는 확정은 아님 |
| API 장애 | 첫 실행 DART_HTTP_503 중단. 다른 목록 정상 응답 확인 후 동일 소규모 실행을 수동으로 1회 재실행해 성공. 자동 재시도 없음 |

검증용 테스트 23개 통과(추가 수집 5개·매출 13개·사례 연결 5개). 새 수집기는 범위 밖 접수번호 거절, 다른 기업 정형 응답 거절, 기존 파일 변경 보존·오류 보고, 재실행 동일 해시, 조회 0건 처리를 확인했다. 기존 전체 검증 결과는 [개선 이력](RECOMMENDATION_IMPROVEMENT_LOG.md)을 따른다. 오늘 수집에 GMS·특허·KOSIS 호출은 없다.

## 재현

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py collect_additional_disclosures --corp-code 00164788 --start 20250101 --end 20251231 --receipts 20250515001982 20250814004056 20251114002729 --structured business_transfer

.\backend\.venv\Scripts\python.exe backend/manage.py test industry_radar.test_disclosure_collection industry_radar.test_revenue industry_radar.test_case_review --settings=config.settings_community_test --noinput
```

루트 `.env`의 기존 DART_API_KEY를 사용하며 키를 명령 인자로 넘기지 않는다. 원문은 `data/raw/additional_disclosures/00164788/`, manifest는 `bundle-4da4444eea2764af.json`이다. 저장 파일은 Git 제외 대상이다. 다른 실행 시 조회 결과 변화에 따라 새 해시 manifest가 생길 수 있다.

문서 최대 3건·목록 최대 3페이지로 제한한다. 성공한 원본은 배타적으로 생성하고 기존 내용이 다르면 덮어쓰지 않는다. 실패 결과는 errors와 실패 종료로 표시한다. 정정 대상은 자동 추정하지 않고 supersedes_receipt=null·review_required로 남긴다. 같은 연도의 분기·수시 사건을 연간 BusinessReport 그룹에 억지로 저장하지 않으며, 기존 DB·승인 상태는 변경하지 않았다.

공식 명세·소스별 범위와 남은 구현은 [데이터 확장 검토](../DATA_SOURCE_EXTENSION.md)를 참고한다. API 호출이 성공한 것과 사업 변화·매출 성과가 검증된 것은 구분한다.
