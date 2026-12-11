# 초기 업무 모델·migration 검토

2026-12-11 작성. ERD의 9개 업무 모델과 migration 파일을 작성했다.
DB 적용은 실행하지 않았다. 기존 vector migration과 데이터는 보존한다.

- `companies/0001_initial`: 기업 원장
- `industry_radar/0002_initial`: 보고서·원문 블록·스냅샷·사례·관찰·청크·게시글·댓글
- 기본 Django User를 참조하며, 업무 테이블보다 vector 확장이 먼저 적용된다.
- 현재 보고서 및 활성 승인 스냅샷의 조건부 unique, 버전별 중복 제약을 포함한다.

## 적용 전 팀 리뷰할 선택

기존 ERD/API의 미정 사항이 모두 합의됐다는 뜻은 아니다.

- 길이 미정 문자열은 PostgreSQL의 길이 제한 없는 varchar로 유지했다.
- 승인자 FK는 감사 이력 보존을 위해 PROTECT로 작성했다.
- 분석·검토는 pending, 파싱 블록은 quarantined로 시작한다.
- 분석 결과·청크는 기본 비활성, 게시글·댓글은 기본 활성이다.
- JSON 기본값은 각각 독립된 dict/list를 사용한다.
- 임베딩 모델명·차원·해시는 임의 기본값을 넣지 않았다. 생성 시 제공해야 한다.
- vector(1536)은 기존 저장 계약이며 현재 GMS 계정의 지원을 새로 검증한 결과가 아니다.

JSON 구조·출처 무결성·회사 일치·상태 전이·논리 삭제 및 API 입력 검증은
후속 serializer/service 구현에서 처리해야 한다. 모델의 PROTECT는 물리 삭제를
막지만 논리 삭제를 자동으로 수행하지 않는다. 세션 설정도 이번 범위에 포함하지 않는다.

## 내일 적용 순서

저장소 루트에서 DB 연결 대상과 기존 데이터 백업을 확인하고 팀 리뷰 후 실행한다.

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
```

실행 환경과 백업은 [개발 환경 안내](LOCAL_SETUP.md), 남은 계약은
[계약 검토](OPENAPI_REVIEW.md)를 참고한다. START_HERE의 모델 미구현 점검은
이번 작성 이전 상태이므로 현재 코드는 이 기록과 함께 확인한다.
