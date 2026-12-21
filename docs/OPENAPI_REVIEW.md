# DB/API 확정 전 남은 결정

## 2026-12-14 회원 기준 기능 설계의 후속 반영

회원 회사 정보 기반 5단계 기능 설계는 [AI.md](AI.md), HTTP 초안은
[API.md](API.md#회원-회사-정보-기반-ai-api-설계)에 기록했다. 실행 가능한 OpenAPI는
회원 분석 GET/POST와 JWT는 반영했다. 추천/RAG 신규 경로와 아래 후속 작업은 별도 구현 대상이다.

| 항목 | 설계 방향 | 미완료 작업 |
|---|---|---|
| 입력 출처 | 공시 기업과 회원 자기소개 경로 분리, me/analysis 구현 | me/recommendations 요청/응답 Schema·구현 |
| 인증·접근 | JWT, 맞춤 AI/RAG는 회사 입력 회원 | 기존 sessionAuth 및 회사 미입력 예외를 실제 코드와 동기화 |
| 데이터 저장 | benchmark.MemberAnalysis/AIUsageEvent·ERD/DBML·migration·권한 테스트 완료 | 실운영 보존 정책과 비정상 실행 복구 절차 |
| 비용 | 회사 분석의 명시 실행·캐시·KST 기본 2회 한도·동시 예약 구현 | 추천/RAG 한도, 장기 usage 실측·비정상 종료 복구 |
| RAG 재전송 | 본인 request_key+본문 해시, 임시 결과 재사용 | OpenAPI 필드·TTL 정리·만료 및 충돌 테스트 |

설계 문서 추가는 이 기능의 구현·기존 endpoint 변경 완료를 뜻하지 않는다.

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
