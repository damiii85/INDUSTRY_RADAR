> 이 폴더는 과거 실제 검증·오류·자료 분석 기록이다. 아래 날짜의 사실과 미실행 범위를 보존한다. 현재 실행·협업은 [START_HERE](../../START_HERE.md), 현재 제출물은 [outputs](../../outputs/README.md)가 기준이다. 과거 경로·수량·팀원 미정 문구를 오늘의 상태로 해석하지 않는다.

# 문제 해결 기록과 설치 대안

‘관측’은 이번 대화/저장소의 실제 기록, ‘안내’는 공식 문서/설정에 따른 해결 절차로 구분한다. 팀원 PC에서 미실행인 안내를 해결 완료로 체크하지 않는다. 일반 PowerShell·프로젝트 루트가 기본이며 관리자 명령은 별도 표시한다. 키/비밀번호/.env/인증 URL은 공유하지 않는다.

## 1. 실제 기록

| 증상·근거 | 확인된 원인/조치 | 실제 결과·선택 이유 |
|---|---|---|
| Git dubious ownership(초기 세션) | sandbox 사용자와 저장소 소유자 차이, 해당 명령에만 safe.directory 예외 | 조회/작업 가능. 전역 safe.directory=* 설정 안 함 |
| Docker config/npipe permission denied(초기 sandbox) | 일반 세션의 Docker 설정/엔진 접근 권한, 권한 확보 실행 | 엔진/컨테이너 확인 성공. 사용자의 Docker 설치 실패와 구분 |
| npm ci EPERM 사용자 캐시 | sandbox 캐시 접근 권한, 권한 확보 후 기존 lock 재실행 | install/build 성공, lock 삭제 없이 해결 |
| Python 3.13만 존재 | 사용자 선택에 따라 3.12.10 설치, 3.13 venv 별도 보관 | 실제 .venv=3.12.10, 기존 Python 삭제 안 함 |
| 3.12 pip 설치 지연 | sandbox 실행 지연, no-cache 권한 확보 실행으로 완료 | 설치/pip check 성공. 일반 PC도 동일 원인이라고 단정하지 않음 |
| 초기 HTTP를 404로 기대한 assertion 실패 | DEBUG=True/빈 Django URL이 설치 페이지를 200으로 반환 | 기대값 수정 후 Django/Vite/프록시 응답 확인. 업무 API 성공 아님 |
| 에스엘 고유번호 매칭 5건 | 동명 법인, 유일한 상장사 005850 확인 | 올바른 corp_code 수집 |
| OpenDART XML strict 파싱 15건 실패 | bare &와 일반 텍스트 꺾쇠가 XML 태그처럼 존재 | 원본 보존·명시 보정 후 본문 오류 0, 의미 검수와 분리 |
| GMS /gmsapi/models 403 | 처음 입력된 요청 주소에서 목록 조회 거절, 키 오류로 단정 못 함 | 사용자가 /api.openai.com/v1/responses로 수정 후 LLM/JSON/임베딩 성공 |
| GMS 올바른 root의 /models 500 | 전체 모델 목록 API 실패 | 두 모델 실호출만 지원 확인, 전체 카탈로그 미검증 |
| 구조화 ID/인용 불일치 | JSON 형식과 근거 정확성은 다름 | 15건 중 최종 13건 기계 검사 통과, 2건 보류 |
| RAG v1 인용 4/21만 일치 | chunk의 여러 ID와 인용 대응이 모호, 생략기호/ID 오류 | hybrid+부모 블록+ID enum 이후 23/23. 같은 개발셋 개선이며 일반 정확도 아님 |

근거는 ENVIRONMENT_CHECK.md, DART_VALIDATION.md, AI_VALIDATION.md, RAG_VALIDATION.md 및 결과 JSON이다. 이번 문서 단계에서 위 조치를 재실행하지 않았다.

## 2. WSL·가상화: 사용자 제시 증상에 대한 대안

사용자가 WSL 0.0% 멈춤/커널 누락/구버전 명령/Store 실패를 포함하도록 요청했다. 상세 오류 로그·각 대안의 성공 기록은 확보하지 않았으므로 아래는 **미실행 해결 안내**다. 공식 근거는 [WSL 설치](https://learn.microsoft.com/en-us/windows/wsl/install), [명령](https://learn.microsoft.com/en-us/windows/wsl/basic-commands), [수동 설치](https://learn.microsoft.com/en-us/windows/wsl/install-manual)다.

| 증상 | 확인 → 조치 → 다음 기준 |
|---|---|
| Virtualization is disabled in firmware | 작업 관리자 CPU 가상화 → INSTALLATION.md의 제조사별 BIOS VT-x/SVM → 저장·재부팅 → ‘사용’ 확인 |
| 설치 0.0% 정체 | 패키지/배포판 단계 구분, Windows Update·네트워크 점검. Store 문제면 update --web-download 또는 공식 MSI. Ubuntu가 필요 없는 프로젝트에서 배포판 재시도를 강요하지 않음 |
| WSL 2 커널 파일 없음 | 최신 WSL 업데이트/재부팅 → version/status. legacy 유지 환경만 공식 kernel MSI. 아키텍처 확인 |
| wsl --version 미인식 | 오래된 inbox WSL 가능. ‘WSL 1로 확정’하지 않음. 공식 stable WSL MSI 후 재확인 |
| Store 업데이트 실패 | 관리자 wsl --update --web-download. 옵션도 미인식이면 [공식 Releases](https://github.com/microsoft/WSL/releases)의 stable 아키텍처별 MSI |
| VirtualMachinePlatform 미활성 | 관리자 DISM으로 필요한 기능만 enable, /norestart 후 재부팅. INSTALLATION.md 명령 참조 |

wsl --shutdown은 Linux 작업/Docker를 종료하므로 저장 후 사용한다. unregister나 Docker 공장 초기화는 데이터 삭제 가능성이 있어 기본 해결 단계가 아니다.

## 3. Docker/이미지

| 증상 | 일반 사용자 확인·해결 | 통과 기준 |
|---|---|---|
| Engine stopped/daemon 연결 실패 | Desktop 실행·대기, Linux containers/WSL 확인. 필요 시 정상 종료→WSL 업데이트→Desktop 재시작 | docker info Server 응답 |
| docker 명령 미인식 | 새 터미널/VS Code 재시작, Get-Command docker와 설치 경로 확인 | docker --version/compose version |
| npipe 권한 오류 | 본인 계정·조직 정책·설치 모드 확인. sandbox 해결책을 그대로 복사하지 않음. all-users 정책이면 관리자와 docker-users 권한 확인 후 재로그인 | 일반 계정 info 성공 |
| 이미지 다운로드 실패 | 인터넷·VPN/프록시·Docker 상태/제한 확인, config/auth 원문 공유 금지. 잠시 후 한 번 재시도 | hello-world/DB pull |
| RAM/WSL/build 조건 미달 | 공식 요구조건·OS 지원 기간 확인. 재설치가 하드웨어 조건을 해결하지 않음 | 요구조건 충족 |

[Docker Windows](https://docs.docker.com/desktop/setup/install/windows-install/)와 [WSL backend](https://docs.docker.com/desktop/features/wsl/)를 따른다. 조직 인증서를 임의 우회하거나 TLS 검증을 끄지 않는다. 프로젝트 DB는 hello-world와 별도다.

## 4. Python/Node/Git

| 증상 | 조치 |
|---|---|
| python이 Store/다른 버전 | Get-Command 확인, py -3.12 또는 Python312 실제 경로. 기존 버전 삭제 안 함 |
| Activate.ps1 정책 | .venv/Scripts/python.exe 직접 사용. 개인 정책 허용 시에만 Process RemoteSigned |
| pip 설치 실패 | 올바른 venv·네트워크·Python·오류 확인. 버전 범위 해제/requirements 삭제 금지 |
| npm.ps1 정책 | npm.cmd 사용 |
| Node 불일치 | .nvmrc의 24.18.0 선택, PATH 중복 확인. lock 삭제 금지 |
| npm ci lock 불일치 | package.json/lock이 함께 공유됐는지 확인. 혼자 덮지 않음 |
| GitLab 401/403 | 접근 권한/PAT scope/SSO 확인. 토큰 URL 금지 |
| origin/develop 없음 | bootstrap 공유 확인. 원격 브랜치 추측 생성/push 금지 |
| dubious ownership | 소유자 확인 후 실제 이 저장소일 때만 `git -c "safe.directory=$((Get-Location).Path)" status`처럼 단일 경로 예외. 팀원은 본인 경로 사용 |

## 5. DB/Django/Vue

| 증상 | 조치·구분 |
|---|---|
| 5432 사용 중 | 조회 후 다른 프로세스 종료 대신 DB_PORT 변경→Compose up→Django 재시작 |
| connection refused | healthy·DB_HOST=127.0.0.1·포트·Engine 확인 |
| password authentication failed | .env는 기존 Volume 암호를 바꾸지 않음. 최초 값 확인/안전 변경, down -v 우회 금지 |
| vector 타입/확장 없음 | available와 installed 구분. 기존 migrate 후 pg_extension 조회 |
| migration 충돌 | 앱 소유자/최신 develop 확인. 삭제/fake/DB 삭제 금지 |
| check 성공인데 DB 실패 | check가 SQL을 보장하지 않음. SELECT 1 확인 |
| /admin/ 없음 | 현재 admin 앱/URL 없음. superuser만으로 UI가 생기지 않음 |
| 기업 API JSON 없음 | 현재 업무 URL 미구현. 초기 화면 200을 API 구현 성공으로 보지 않음 |
| Vite proxy 실패 | Django 8000/target/동일 호스트 확인 |
| 5173 충돌 | 실제 출력 포트 또는 --port 5174. 향후 CSRF origin도 맞춤 |
| 로그인 POST 403(향후) | bootstrap·회전 토큰·쿠키·origin 확인. csrf_exempt/무조건 CORS 허용 금지 |

## 6. API·검증 데이터

DART 010/011/012/020은 키 등록/사용/IP/제한 확인이다. GMS 인증·주소·모델·크레딧은 별도 확인한다. 목록 API 실패는 특정 모델 미지원과 다르다. 기존 캐시는 새 키 인증 검사가 아니다. 필요할 때 SETUP의 최소 호출만 한다.

파일 없음이면 data가 Git 제외인 것을 먼저 확인한다. pgvector_validation은 벡터 파일이 필요하다. 회사 데이터가 없다고 새 migration을 만들지 않는다. 인용이 틀리면 통과 처리/문장 자동 교체 대신 rejection과 재검토를 남긴다.

향후 기록은 날짜/PC·OS·버전/명령·폴더/안전 오류/원인 근거/조치/실제 결과/미실행 대안/후속 과제다. 비밀값·전체 .env·인증 URL·전체 GMS 응답은 붙이지 않는다.

## 2026-12-14 — 기업분석 수집·파싱 착수

환경: Windows PowerShell, 프로젝트 backend/.venv, PostgreSQL 16+pgvector Docker.
브랜치 feature/company-analysis. 아래는 이 날짜의 실제 실행 기록이다.

### DB-01: Django check 통과 후 DB 연결 실패

- 증상: check는 통과했지만 showmigrations가 connection timeout으로 실패.
  docker compose ps도 Docker 엔진 named pipe를 찾지 못했다.
- 원인 근거: 샌드박스 밖 재조회에서도 동일하게 엔진 미연결·DB timeout 확인.
  사용자 Docker 연결 후 컨테이너 healthy 및 migration 적용 상태 조회 성공.
  check 통과는 DB 연결 성공의 증거가 아니었다.
- 조치: 사용자가 Docker를 연결했다. DB 볼륨 삭제나 migration 재생성은 하지 않았다.
- 검증: 기업/업무 migration 적용 확인. collect_dart_report로 현대자동차
  2024 보고서 20250312001148 저장(created), 재실행 unchanged. 보고서 1건,
  원문 파일 존재 및 DB SHA-256 일치 확인.
- 남은 범위: 다른 PC 재현은 미검증.

### PARSE-01: 실제 원문에서 사업 내용 추출 결과가 비어 있음

- 재현: parse_dart_report --receipt 20250312001148 최초 실행에서
  PARSER_BUSINESS_SECTION_EMPTY 발생.
- 조사: ZIP의 XML 멤버·제목·파싱 오류 위치를 조회했다. 사업 내용 제목은 존재했으나
  원문에 bare ampersand와 XML 문법으로 유효하지 않은 꺾쇠 텍스트 등이 있었고,
  초기 단순 복구 트리에서 태그 불일치 오류가 다수 관측됐다.
  손상된 계층과 상위 P/TABLE 중복 제외 조건의 상호작용을 원인으로 추정했다.
  모든 오류의 개별 인과관계를 확정한 것은 아니다.
- 조치: DTD/엔티티 거부 후 알려진 DART 태그 외 꺾쇠 문자열을 텍스트로 보존하고
  bare ampersand를 이스케이프한다. 복구 모드·보정 횟수·오류 위치/종류를
  source_locator에 남기고 복구된 문서의 모든 블록은 quarantined로 저장한다.
  원본 ZIP은 수정하지 않았다. active_parser_version은 설정하지 않았다.
- 실제 결과: 문단 148개·표 43개 저장. 두 번째 실행 unchanged, 총 191개 유지.
  모든 블록에 출처 위치 존재 확인. 전체 수집/파싱 테스트 16개와 Django check 통과.
- 한계: 추출 개수는 완전성 증거가 아니다. 원문 대조 의미 검수와 누락 검사가 남았다.
  알 수 없는 태그 보정이 유효한 구조까지 텍스트로 바꿀 가능성이 있어 검토가 필요하다.
  모든 블록을 일괄 승인하거나 이 결과를 즉시 AI/RAG 입력으로 쓰지 않는다.

### TEST-01: 격리 SQLite 테스트 migration 의존성 충돌

- 증상: 수집 테스트용으로 companies migration을 비활성화하자 accounts의
  companies.0001_initial 의존성이 없어 NodeNotFoundError 발생.
- 조치: settings_collection_test에서 accounts도 syncdb 대상으로 설정했다.
  실제 DB 설정이나 기존 migration 파일은 변경하지 않았다.
- 검증: 메모리 SQLite에서 테스트 16개 통과. PostgreSQL 잠금·벡터 검색 검증을
  대신하지 않으며 실제 PostgreSQL 저장·재실행은 별도로 확인했다.

### PARSE-02: 문서 전체 오류와 정상 문단을 구분

- 배경: v1은 문서 전체 복구 여부로 191개 블록을 모두 격리해 분석 입력이 없었다.
- 조치: business-xml-v2를 추가했다. 원본 XML의 해당 줄에서 P 조각을 추출해
  별도로 엄격 파싱하고, 추출 텍스트와 직전 절 제목이 기존 블록과 같은지 검사한다.
  통과한 문단만 ready이며 표·실패 문단은 격리를 유지한다. v1은 보존했다.
- 결과: v2의 191개 중 ready 141개, quarantined 50개. AI 입력 선정은
  ready 문단 중 관련 절의 제한된 표본 18개·6,342자다.
- 한계: 문서 전체 구조나 의미 정확성을 승인한 것이 아니다. 복잡한 태그/줄 구조는
  보수적으로 제외될 수 있다. 활성 파서 버전은 아직 설정하지 않았다.

### AI-01: 첫 서비스 구조화 호출 HTTP 401

- 명령: analyze_dart_report --receipt 20250312001148.
- 실제 결과: AI_HTTP_401_NO_RETRY. 인증 거부 이후 자동 재호출하지 않았고
  임베딩 단계에 진입하지 않았다. CompanySnapshot 0건 확인.
- 원인 근거: HTTP 401까지 확인했다. 만료 키/잘못된 키/계정 권한 등 구체적
  원인은 아직 확정하지 않았다. 사용자에게 루트 .env의 GMS_KEY 확인을 요청했다.
- 기록: data/processed/company_analysis 아래 입력·모델/버전·안전 오류 코드를
  저장했다. 키·인증 헤더·공급자 오류 원문은 출력하거나 저장하지 않았다.
- 회귀: 인증 실패/시간 초과 자동 재시도 없음, 비밀값 echo 차단, 거부·불완전 응답,
  벡터 차원/NaN, 허용 ID/제공 인용, 격리 블록 제외, 실패 후 캐시 재개를 포함해
  테스트 총 34개 통과.
- 상태: 인증 설정 확인 대기. 실제 모델의 구조화·임베딩 성공은 미검증이다.

#### AI-01 후속: 키 수정 후 해결

- 사용자가 GMS 키를 수정한 뒤 같은 명령을 수동 실행했다. 실제 구조화와 임베딩에
  성공했고 CompanySnapshot 1번을 review_required/is_active=false로 저장했다.
- 사실: 주요 사업 4개, 제품/서비스 4개, 신사업 1개, 사업 변화 2개, 기술 0개.
  허용 ID·제공 인용 검사 14개 통과. 기술 빈 배열을 추측으로 채우지 않았다.
- 실제 응답 모델은 gpt-6-luna와 text-embedding-3-small, 임베딩은 1,536차원.
  구조화 17.148초/9,591토큰, 임베딩 2.024초/69토큰. 단일 실행 관측이며
  전체 모델 지원·처리량·비용을 보장하지 않는다.
- 재실행 unchanged 확인. 동일 입력/모델/버전에서 snapshot을 재사용했다.
- 상태: 이번 인증 오류는 키 수정 후 재현되지 않음. 이전 키의 정확한 실패 사유는
  확정하지 않았다. 의미 검토·추천·RAG 검증은 후속 범위다.

### MEMBER-01: 입력 변경·중복 요청·과금 제어

2026-12-14, feature/company-analysis. 실제 장애 발생 주장과 구분한 구현·검증 기록이다.

- 구현: MemberAnalysis/AIUsageEvent와 JWT 기반 내 회사 분석 GET/POST.
  사용자 행 잠금으로 입력 변경·예약·KST 일일 기본 2회 한도를 직렬화한다.
  네트워크 중 DB 잠금은 해제하며 partial unique로 사용자당 running 1개를 제한한다.
- 검토한 위험: 처리 중 회사 소개가 수정되면 오래된 결과를 최신으로 표시할 수 있다.
  당시 입력을 validation.source_input에 보존하고 응답을 stale로 구분했다.
  소개를 이전 값으로 복원하면 동일 해시의 완료 결과를 다시 선택한다.
- 재사용: 완료 결과는 한도 소진 또는 다른 요청 진행 중에도 제공한다. 관심만 바뀌면
  특징을 재사용하며 임베딩 실패 뒤 명시적 재실행은 성공한 구조화부터 재개한다.
- 오류: 인용 불일치는 502, 외부 AI 오류는 503, timeout은 504+uncertain이다.
  공급자 호출을 시도한 실패도 일일 횟수에 포함한다. 자동 재시도는 없다.
- DB: pgvector 확장 선행 의존성을 새 migration에 명시했다. 개발 DB에는
  benchmark.0001_initial의 새 테이블 2개만 적용했고 기존 기업/보고서/스냅샷
  각 1건을 전후 확인했다. 테스트용 합성 회원은 별도 임시 PostgreSQL DB에만 생성했다.
- 검증: 최종 PostgreSQL 회원 테스트 23개 중 22개 통과, 유료 실호출 1개는 기본 skip.
  유료 테스트는 앞선 별도 opt-in 실행에서 실제 GMS 구조화·1536차원 임베딩 저장 성공.
  기존 공시·회원 테스트 44개 통과. 최초 SQLite 통합 실행 66개 중 64개 통과,
  PostgreSQL 잠금과 유료 실호출 2개는 각각 분리 검증했다. 이후 캐시 회귀 1개를 추가했다.
  커밋 직전 최종 SQLite 통합 검증은 67개 중 65개 통과, 같은 2개는 별도 검증으로 skip했다.
  migration 일관성·Django check·초기 도메인 migration 테스트도 통과했다.
- 한계: Vue 버튼·결과 화면, 추천/RAG, 비정상 프로세스 종료의 running 복구 명령은
  아직 미구현이다. 임의로 running을 지우거나 timeout 요청을 반복하지 않는다.

### DOC-01: OpenAPI 검증 도구와 임시 파일 권한

- 기본 venv에 YAML/OpenAPI validator가 없어 git 제외 tmp/openapi-validation에
  PyYAML 6.0.3/openapi-spec-validator 0.7.2를 설치했다. requirements는 변경하지 않았다.
- 설치한 사용자와 샌드박스 계정의 파일 접근 권한 차이로 첫 import가 실패했다.
  설치 사용자 권한으로 실행해 전체 OpenAPI 스키마·참조 검증 성공을 확인했다.
- 프로젝트 소스나 인증 설정을 우회 수정하지 않았다.

### UI-01: 샘플 검색·상세를 실제 데이터에 연결

2026-12-14, feature/company-api-ui. KAN-8의 c406dc3 코드에서 분기했다.
분기 시 origin/develop에는 KAN-8 MR이 아직 반영되지 않았다.

- 확인: 기존 검색/상세는 sampleCompanies 기반이었다. 재무 컴포넌트는 ID 1에
  가상 삼성 수치를 연결하므로 실제 DB의 ID 1(현대자동차)로 단순 전환하면 오표시 위험이 있었다.
- 조치: 검색·상세·보고서를 실제 DB API에 연결하고 실제 상세에서 가상 재무·타임라인을
  분리했다. 승인된 결과만 available_years에 포함하고 collected_years와 검토 상태를 구분한다.
  공개 응답에 facts·벡터·원문 경로·임의 cached profile 항목을 넣지 않는다.
- 보고서 선택: 과거 as_of에서 유효한 정정 전 버전도 선택할 수 있도록 현재 is_current 대신
  기준일 안의 최신 버전을 계산했다. 최신 철회를 과거본으로 보완하지 않는다.
- 회원 화면: 기존 회사 입력 아래 동의·분석 실행·결과·근거·정보 부족·stale·한도·오류를
  추가했다. 회사 정보 미로드/미저장 입력/진행 중에는 실행을 차단한다. 새로고침과 저장은
  AI를 호출하지 않으며, 401만 토큰 갱신 후 1회 재시도하고 503 등은 자동 반복하지 않는다.
- API 검증: 새 공개 API 테스트 10개를 PostgreSQL에서도 통과했다. 통합 테스트는
  77개 중 75개 통과, 기존 PostgreSQL 잠금·유료 GMS 테스트 2개는 해당 격리 설정에서 skip했다.
  실제 개발 DB 검색/상세/보고서 JSON은 OpenAPI 응답 스키마와 일치했다.
- 브라우저: 실제 DB의 현대자동차 검색→상세→DART 링크·검토 대기를 확인했다.
  회원 동의·실행·결과·토큰 갱신·새로고침·미저장 입력·저장 후 stale·503·한도·모바일은
  합성 API 응답으로 검증했다. 실제 회원 정보 전송·이번 검증의 유료 GMS 호출은 없었다.
  브라우저 pageerror 0건, 390px 화면 가로 넘침 없음. Vue build 통과.
- 환경: 최초 루트에서 npm build 실행 시 스크립트가 없어 frontend로 작업 경로를 수정했다.
  이후 esbuild 상위 경로 접근 제한은 사용자 환경에서 같은 빌드를 실행해 통과했다.
  버전/lockfile/프로젝트 의존성을 변경하지 않았다. 브라우저 도구는 git 제외 tmp에만 설치했다.
- 한계: 실제 회원의 브라우저→실제 GMS 전체 흐름은 이번에 재호출하지 않았다.
  추천·사업 변화·RAG·실제 재무 차트 연결은 미구현이다. 현재 개발 DB의 수집 기업은 1개다.

### FLOW-01: 실제 사용자 조사 흐름 점검

2026-12-14 사용자 피드백. fix/company-research-flow에서 수정했다.

| 증상 | 확인 원인 | 조치·실제 결과 |
|---|---|---|
| 2024년만 선택 가능 | 실제 보고서가 1건뿐 | 2023/2025년을 추가 수집·파싱, 2023~2025 선택 확인 |
| 로그인 후에도 커뮤니티 로그인 요청 | CommunityPage의 정적 로그인 문구 | auth.ready/user로 분기, 회원은 댓글 저장 미구현 안내. 실제 CRUD는 별도 |
| 상세에서 회사 분석을 누르면 마이페이지로 이동 | 상세에 회원 회사 정보 로드/분석 영역 없음 | 저장된 본인 프로필을 읽고 상세 안에서 기존 MemberAnalysisPanel 실행·조회 |
| 기본 기업 정보·사업개요를 읽기 어려움 | 실제 profile 표시 누락, 분석 미승인 상태만 표시 | 대표자/영문명/설립일/홈페이지와 선택 연도의 검증된 원문 발췌 표시 |
| 특징 정리 결과를 신사업 추천으로 오해 | 입력 분석의 목적 구분 부족, 추천 API 미구현 | 입력 특징과 추천을 명시적으로 구분. 데이터/엔진 부재를 완료처럼 표시하지 않음 |

사업개요 첫 검증에서 금융 자회사 문단이 먼저 표시되는 문제가 발견됐다.
제조 부문 첫 P의 E&M 같은 단독 ampersand 때문에 v2 독립 문단 검증에 실패했고,
준비된 다음 사업개요를 골랐기 때문이다. business-xml-v3에서 해당 문자만
이스케이프한 뒤 엄격 파싱·원문 텍스트·절 제목 일치를 확인한다. 원문 태그 구조는
복구하지 않고 이전 블록 버전도 보존한다. 회귀 테스트와 실제 2024년 제조 부문 발췌를 확인했다.
화면에는 사업부문 제목과 원문 발췌임을 표시하고, 원문 발췌와 미승인 AI facts를 구분한다.

검증: 통합 81개 중 79개 통과, 기존 PostgreSQL 잠금/유료 GMS 2개 skip.
공개 API PostgreSQL 13개 통과, Vue build·OpenAPI/실제 응답 검증 통과.
Chrome에서 실제 3개 연도·사업개요·출처를 확인했다. 회원 상세 내 분석·미이동·캐시와
커뮤니티 회원/비회원 분기는 합성 API 응답으로 검증했으며, 실제 회원 정보/유료 GMS 추가 호출은 없다.

남은 상태: 기업은 여전히 현대자동차 1개, AI 스냅샷은 검토 대기 1개,
BusinessCase/CaseObservation은 0개다. 여러 기업/연도의 검토된 사례 확보와
추천 API·설명·RAG·커뮤니티 CRUD 구현은 아직 필요하다. 연도 확대만으로 추천이 완성되지 않는다.

### 후속 기록 양식

```text
ID / 날짜 / 단계:
상태: 조사 중 | 임시 완화 | 해결 | 재검증 필요
환경·코드/모델/프롬프트 버전:
증상·안전한 오류 코드:
재현 명령·입력 식별자(비밀 제외):
기대 결과 / 실제 결과:
원인 근거 / 아직 가설인 부분:
조치 / 선택 이유:
검증 명령·결과:
남은 한계·후속 작업:
```


2026-12-14: [Recommendation implementation, data review gates and validation](../reviews/RECOMMENDATION_IMPLEMENTATION.md).

2026-12-15: [추천 개선 이력·검증 수치·향후 측정 기준](RECOMMENDATION_IMPROVEMENT_LOG.md). 계획/사건 날짜 혼동, 반복 투자 사건, 사례 연결·변경 보호와 근거 인용 차단의 재현 증거 및 미측정 지표를 기록했다.
