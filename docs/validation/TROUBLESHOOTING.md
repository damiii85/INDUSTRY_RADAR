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
