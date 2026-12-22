# DB/API 확정 전 남은 결정

2026-12-22 개발 브랜치의 HTTP 경로는 [OpenAPI](openapi.yaml)와 [API 계약](API.md)을 참고한다. 회원 JWT, 소셜 로그인·동의, 기업 공시와 사례 채팅, 전략·저장 보고서, 커뮤니티 반응을 포함한다.

## 초기 설계 검토 기록 (2026-12-11~14)

아래 내용은 당시 필드와 구현 순서를 합의하기 위해 남긴 검토 기록이다.

> 2026-12-11 인증은 JWT로 변경 승인됐다. 닉네임·회사 프로필·구글 최초 설정은 [ACCOUNT_ONBOARDING.md](ACCOUNT_ONBOARDING.md)를 따른다. 아래 세션 방향 항목은 이전 상태다. 추가 모델/마이그레이션, settings, OpenAPI와 응답 계약을 함께 갱신한 후 구현을 검증해야 한다.

2026-12-11 정리. 상세 작업 절차는 [START_HERE](../START_HERE.md)로 통합했다. 기존 25개 API·9개 업무 모델의 범위는 유지하며, 세부 계약과 구현은 아래 사항을 결정한 후 맞춘다.

| 항목 | 현재 상태 | 다음 작업 |
|---|---|---|
| 문자열 길이·빈값 | 여러 varchar의 정책 미정 | 모델/API 입력 정책 함께 합의. PG에서 무제한 varchar 자체가 오류는 아님 |
| Case/Observation 검토 상태 | 전체 상태 집합 미정 | Snapshot 공통 집합 공유 여부·전이·공개 조건 결정 |
| 승인자 삭제 | reviewed_by on_delete 미정 | PROTECT/SET_NULL과 감사 이력 보존 합의 |
| BusinessCase 승인 이력 | 승인자/시각 필드 없음 | 필드 추가 또는 검수 manifest 보존 결정 |
| 생성·임베딩 전 기본값 | 일부 필수 메타데이터 저장 시점 미정 | pending/비활성/NULL·blank·모델/차원 기록 시점 명시 |
| 집계·정렬 | analysis_status/available_years/latest_stage·부분 날짜 | 준비 상태/집계/정렬 정책·unknown을 서버에서 일관되게 계산 |
| 관찰 DTO | 타임라인/사례 상세 두 구조 | 공통 구조 또는 명시적 축약 구조 합의 |
| 세션·오류 | 방향은 세션+CSRF, 실제 설정 없음 | sessions/middleware·익명 401·CSRF JSON·origin 구현/검증 |

이미 반영한 설계: filed_at_precision date/datetime/unknown, 긴 원문 생략 시 첫 20000자 조각, Citation 위치/정정 메타데이터 보강, 추천 query.rcept_no, 내부 data_pending→409 analysis_not_ready·GMS→503 ai_unavailable. 실제 모델/API에 구현됐다는 뜻은 아니다.

기존 DB·migration·원문을 삭제하거나 --fake로 미정 사항을 우회하지 않는다. 현재 DB 연결/실제 적용 이력은 직전 읽기 점검에서 실패해 미확인이다. 수정 시 ERD.md/ERD.dbml·API.md/openapi.yaml·코드·관련 화면/seed/테스트를 같은 MR에서 갱신한다.
