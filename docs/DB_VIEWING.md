# 개발 DB 직접 조회

저장소 루트 PowerShell에서 실행한다. Docker DB가 실행 중이어야 한다.

```powershell
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

컨테이너에 설정된 계정을 사용하므로 비밀번호를 명령에 입력할 필요가 없다.
접속 후 아래 SQL을 실행한다. 세미콜론까지 입력해야 실행된다.

```sql
\dt

SELECT id, name, corp_code, stock_code
FROM companies_company;

SELECT id, company_id, fiscal_year, rcept_no, report_name,
       analysis_state, active_parser_version
FROM industry_radar_businessreport;

SELECT report_id, parser_version, kind, review_state, COUNT(*)
FROM industry_radar_sourceblock
GROUP BY report_id, parser_version, kind, review_state;

SELECT id, block_key, section_path, LEFT(text, 200), source_locator
FROM industry_radar_sourceblock
ORDER BY report_id, "order"
LIMIT 5;

\q
```

`\d industry_radar_sourceblock`은 테이블 구조, `\x auto`는 긴 행을 세로로
표시한다. `\q`로 나간다. 조회는 SELECT를 사용한다.

GUI 도구를 사용한다면 PostgreSQL 연결의 Host는 `127.0.0.1`, Port는
`.env`의 DB_PORT(기본 5432), Database/User/Password는 각각 DB_NAME,
DB_USER, DB_PASSWORD를 입력한다. 비밀번호는 화면 공유나 캡처에 포함하지 않는다.

## 회원 분석·사용량 조회

아래 테이블은 회원의 비공개 정보다. 개발 DB의 본인 검토용이며 공개 화면에 반환하지 않는다.

```sql
SELECT id, profile_id, status, embedding_dimensions, error_code, created_at
FROM benchmark_memberanalysis
ORDER BY id DESC;

SELECT id, user_id, operation, status, reserved_calls, actual_calls,
       safe_error_code, created_at
FROM benchmark_aiusageevent
ORDER BY id DESC;
```

기존 마이페이지 하단에 ‘우리 회사 특징 분석’ 영역을 연결했다. JWT로
`GET /api/benchmark/me/analysis/`에서 해시/상태를 조회한 후
`POST`에 expected_profile_hash와 external_ai_consent=true를 보내는 방식이다.

브라우저에서 http://127.0.0.1:5173/companies 로 접속해 ‘현대’를 검색하면 현재 수집된
현대자동차의 실제 보고서와 검토 상태를 볼 수 있다. 다른 기업은 수집 후 검색된다.
추가 수집 후 현대자동차 사업연도는 2023·2024·2025를 선택할 수 있다.
상세의 대표자·설립일·홈페이지·사업개요는 화면에서 읽고 출처도 확인할 수 있다.
회원은 http://127.0.0.1:5173/mypage 에서 회사 정보 저장 후 분석 동의를 확인하고 시작한다.
새 분석은 실제 GMS를 호출하며 기존 완료 결과 조회·새로고침은 호출하지 않는다.
마이페이지 회사 정보가 있으면 기업 상세에서도 동일한 특징 분석·저장 결과 조회를 사용할 수 있다.
