# clone 이후 프로젝트 설정·실행

처음 PC 설치는 [INSTALLATION.md](INSTALLATION.md), 매일 작업은 [DAILY_WORKFLOW.md](DAILY_WORKFLOW.md), 오류는 [TROUBLESHOOTING.md](TROUBLESHOOTING.md)를 따른다. 기준일 2026-12-07. 아래 절차는 팀원 PC에서 미실행이다. 이전 PC 검증은 [ENVIRONMENT_CHECK.md](ENVIRONMENT_CHECK.md)에 보존한다. 이번 작업은 문서만 갱신했으며 설치·migrate·API 호출을 하지 않았다.

## 0. 현재 실행되는 것과 개발할 것

현재 Django 업무 모델/URL은 비어 있고 Vue는 Industry Radar 제목만 표시한다. 인증·검색·추천·RAG 서비스 API는 승인 후 개발한다. Pinia/Axios/Router/pytest도 목표 스택이며 아직 설치 목록에 없다. 설치가 끝나면 **개발 환경 기동**을 확인할 수 있지만 MVP 기능 완성이 아니다.

실제 origin은 `https://lab.ssafy.com/pyd0805/finalpjt.git`다. 팀원 검토용 기준선은 기존 `feature/dev-environment` 브랜치로 공유한다. 환경 구성과 설계 검토에는 develop이 필요하지 않으며 기능 개발은 팀의 설계 승인 후 시작한다.

별도 표시가 없으면 일반 PowerShell, 관리자 불필요·재부팅 불필요다. 루트는 본인이 clone한 `finalpjt` 폴더다. 프롬프트의 `PS C:\...>`까지 복사하지 않는다.

## 1. Git 설정·인증·clone

목적은 개인 작업자를 식별하고 승인된 코드를 내려받는 것이다. 어느 폴더에서든 본인 값으로 설정:

```powershell
git config --global user.name "본인 이름"
git config --global user.email "본인 GitLab 이메일"
git config --global --get user.name
git config --global --get user.email
Set-Location ([Environment]::GetFolderPath('Desktop'))
git clone --branch feature/dev-environment https://lab.ssafy.com/pyd0805/finalpjt.git
Set-Location finalpjt
code .
git status
git branch -a
```

GitLab에 본인 SSAFY 계정으로 로그인해 접근 권한을 먼저 확인한다. [공식 clone 안내](https://docs.gitlab.com/topics/git/clone/)와 [PAT 안내](https://docs.gitlab.com/user/profile/personal_access_tokens/)를 참고하되 학교 서버의 SSO 정책을 우선한다. Credential Manager 요청 창에서 인증하고, 2FA/비밀번호 인증 제한이면 clone용 read_repository, 개발 push용 write_repository 범위 PAT를 사용한다. 토큰은 URL·문서·명령 이력에 넣지 않고 인증 요청 창에만 입력한다. clone 성공과 브랜치 목록 확인이 다음 단계 기준이다.

이미 finalpjt가 있으면 status부터 확인하고 중첩 clone하지 않는다. 작업 트리가 깨끗한 경우 아래 명령으로 공유 브랜치를 확인한다. 기존 변경은 먼저 담당자와 보존 방법을 정한다.

```powershell
git fetch origin
git switch feature/dev-environment
git pull --ff-only origin feature/dev-environment
```

현재 단계는 기준선 검토다. develop 및 기능 브랜치 운영은 [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md)의 설계 승인 후 절차를 따른다. dirty 상태에서 switch/pull하거나 reset --hard/force로 우회하지 않는다. Git Bash도 본인이 clone한 폴더에서 같은 Git 명령을 사용한다.

## 2. Python 가상환경

목적은 다른 프로젝트 패키지와 분리하는 것이다. **루트**에서:

```powershell
py -3.12 --version
py -3.12 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe --version
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\.venv\Scripts\python.exe -m pip check
```

정상은 Python 3.12.10, 설치 완료, `No broken requirements found.`. backend/requirements.txt는 루트 requirements.txt를 참조한다. 기존 .venv가 다른 Python이면 pyvenv.cfg를 확인하고 팀과 처리하며 덮어쓰지 않는다. 과거 보관본 `.venv-python313`은 현재 실행 환경이 아니다.

활성화를 원하면 PowerShell:

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
python --version
```

Git Bash(루트에서):

```bash
cd backend
source .venv/Scripts/activate
python --version
```

정상은 `(.venv)`와 3.12.10이다. PowerShell 정책으로 막히면 활성화하지 않고 루트의 `.\backend\.venv\Scripts\python.exe`를 직접 쓰는 것이 우선이다. 개인 PC 정책이 허용할 때만 `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` 후 활성화한다. global/Unrestricted/관리자 설정은 필요 없다. py가 없다면 INSTALLATION.md의 실제 Python312 경로로 실행한다. 아래 설명은 다시 **루트** 기준이다.

## 3. .env 생성·설정

backend에 있다면 `Set-Location ..` 또는 Git Bash `cd ..`로 루트에 돌아온다. 이미 루트면 한 단계 더 올라가지 않는다. **기존 파일은 보존**한다.

PowerShell:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Git Bash:

```bash
[ -f .env ] || cp .env.example .env
```

VS Code에서 루트 .env를 직접 편집한다. .env.example에는 아래 AI 주소와 모델명이 기본값으로 들어 있다. 비어 있는 인증키와 Django 비밀키·DB 비밀번호 예시는 각자 개인 값으로 설정한다. 인증키는 각자 발급받아 넣고 frontend/VITE_*에는 넣지 않는다.

| 변수 | 의미·입력 |
|---|---|
| DJANGO_SECRET_KEY | 개인 무작위 Django 서명 키, change-me 교체 |
| DJANGO_DEBUG | 로컬 True, 배포 False. 현재 코드는 True/1/yes를 참으로 처리 |
| DB_NAME | industry_radar 권장 |
| DB_USER | radar_user 권장 |
| DB_PASSWORD | 개인 무작위 비밀번호, change-me 교체 |
| DB_HOST | 127.0.0.1, Django가 컨테이너 밖이므로 db가 아님 |
| DB_PORT | 기본 5432, 충돌 시 5433 등 |
| DART_API_KEY | 본인 OpenDART 키 |
| GMS_KEY | 본인 GMS 키, 프로젝트 기본 이름은 GMS_API_KEY가 아님 |
| GMS_BASE_URL | https://gms.ssafy.io/gmsapi/api.openai.com/v1 |
| LLM_MODEL | gpt-6-luna |
| EMBEDDING_MODEL | text-embedding-3-small |

검증 차원은 1536이며 현재 별도 환경변수는 없다. 터미널의 기존 환경변수는 .env보다 우선하므로 예상과 다른 DB/모델이면 확인한다. 로컬 생성 예(출력은 본인 .env에 입력하고 공유하지 않음):

```powershell
.\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
.\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(24))"
git check-ignore .env
git ls-files .env
```

정상은 check-ignore에 `.env`, ls-files에는 출력 없음이다. 이미 추적 중이면 키를 공유하지 말고 담당자에게 제거/폐기를 상의한다. .env.example에는 실제 키를 넣지 않는다.

**발급:** [OpenDART 공식 신청](https://opendart.fss.or.kr/uss/umt/EgovMberInsertView.do)에서 본인 정보·사용 목적·인증 절차를 완료하고 메일/인증키 관리에서 결과를 확인한다. GMS는 SSAFY가 제공한 공식 교육/로그인 안내로 본인 계정의 키·지원 모델·크레딧을 확인한다. 공개 루트 `https://gms.ssafy.io/`는 이전에 오류 페이지였고 상세 키 발급 화면은 확인하지 못했다. 확인되지 않은 메뉴/발급 URL을 만들지 않는다. 공식 접근 안내가 없으면 교육 담당자에게 요청한다. 팀원 키를 복사하지 않는다.

## 4. DB 실행·Volume

루트, Docker Desktop Engine running 상태에서:

```powershell
docker compose config --quiet
docker compose up -d --wait db
docker compose ps
docker volume ls
```

정상은 config 출력 없음/성공, db healthy, localhost 포트, `industry-radar_postgres_data` Volume이다. 실제 Compose는 pgvector/pgvector:pg16 digest 고정이며 PostgreSQL 16.16/pgvector 0.8.7이 재현 기준이다. 최신 이미지로 임의 변경하지 않는다.

아래 -U/-d는 위의 DB_USER/DB_NAME 예시를 사용했을 때만 맞다. 바꿨다면 이름만 수정하고 암호는 명령에 넣지 않는다.

```powershell
docker compose exec db psql -U radar_user -d industry_radar -c "SELECT version();"
docker compose exec db psql -U radar_user -d industry_radar -c "SELECT name,default_version,installed_version FROM pg_available_extensions WHERE name='vector';"
```

정상은 PostgreSQL 16.16과 vector default_version 0.8.7이다. 최초 installed_version은 비어 있을 수 있다. 이미지의 확장 파일과 DB의 CREATE EXTENSION은 다르며 다음 migrate가 적용한다.

| 명령 | 용도 |
|---|---|
| docker compose up -d | 생성/필요 시 재생성·백그라운드 실행, 현재 DB 하나 |
| docker compose ps | 상태·포트 |
| docker compose logs --tail 50 db | 최근 로그. -f는 실시간, Ctrl+C는 로그 보기만 종료 |
| docker compose stop db | 컨테이너 중지, 데이터 보존 |
| docker compose start db | 기존 중지 컨테이너 시작. 설정 반영은 up 사용 |
| docker compose down | 컨테이너/네트워크 제거, named volume 보존 |

**down -v와 volume prune은 데이터 삭제 위험이 있어 일반 종료에 사용하지 않는다.** 컴퓨터 재부팅 후에는 Desktop 실행→up -d --wait db. 각자 로컬 Volume/DB는 자동 동기화되지 않는다. .env 암호 변경만으로 기존 Volume의 DB 암호가 바뀌지 않는다.

5432 충돌은 `Get-NetTCPConnection -LocalPort 5432 -ErrorAction SilentlyContinue`로 조회한다. 다른 프로세스를 임의 종료하지 말고 DB_PORT=5433으로 맞춘 뒤 up -d --wait db와 Django를 재시작한다. 컨테이너 내부는 계속 5432다. 다음 단계 기준은 DB healthy이며 상세 오류는 TROUBLESHOOTING.md를 따른다.

## 5. Django·마이그레이션·관리자

루트에서:

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
.\backend\.venv\Scripts\python.exe backend/manage.py shell -c "from django.db import connection; c=connection.cursor(); c.execute('SELECT 1'); print(c.fetchone()); c.close()"
docker compose exec db psql -U radar_user -d industry_radar -c "SELECT extversion FROM pg_extension WHERE extname='vector';"
docker compose exec db psql -U radar_user -d industry_radar -c "SELECT '[1,0,0]'::vector <=> '[1,0,0]'::vector AS cosine_distance;"
```

정상은 check 문제 없음, migrate OK/No migrations to apply, showmigrations의 [X], `(1,)`, vector 0.8.7, distance 0이다. check만으로 DB 연결 성공으로 보지 않는다. **팀원은 받은 migration에 migrate만 실행**하고 설치 때문에 makemigrations를 만들지 않는다. 기존 migration/DB/Volume 삭제 금지다.

관리자 계정이 필요한 경우 본인 로컬에서:

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py createsuperuser
.\backend\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

암호는 본인이 입력하고 공유하지 않는다. 현재 django.contrib.admin/관리자 URL이 없어 **계정만 만들었다고 /admin/ UI가 생기지 않는다**. 활성화한 backend 터미널에서는 같은 명령을 `python manage.py …`로 실행한다.

`http://127.0.0.1:8000/`의 초기 Django 화면이 현재 정상 응답 예다(DEBUG=True/빈 URL). 서비스 완료가 아니다. 향후 API 구현 후 API.md의 실제 JSON 경로로 확인한다. 서버 터미널은 켜 둔다.

## 6. Vue 설치·실행·프록시·빌드

새 일반 PowerShell, 루트에서:

```powershell
Set-Location frontend
node --version
npm.cmd --version
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

기준은 Node 24.18.0/npm 11.16.0. Vite가 표시한 주소(기본 `http://127.0.0.1:5173/`)에서 제목이 나오면 통과다. lock을 맞추려고 무조건 npm install/lock 삭제를 하지 않는다. 의존성 변경이 있을 때만 ci를 다시 실행한다.

같은 Vite 주소의 `/api/`에 접속해 **Django 초기 화면**이 반환되는지 Network Response로 확인하면 현재 개발 프록시를 점검할 수 있다. Vue index fallback과 구분한다. 업무 API는 아직 없어 기업 JSON을 기대하지 않는다. 현재 프록시 성공은 로그인/POST CSRF 검증이 아니다. 인증 MR에서 신뢰 origin을 명시하고 검증한다.

프론트는 상대 경로 `/api/...`를 사용하고 실제 proxy target은 127.0.0.1:8000이다. Django만 8001로 바꾸면 연결되지 않는다. 개발 중 localhost와 127.0.0.1을 섞지 않는다. 5173 충돌 시 표시된 실제 포트를 쓰거나 `npm.cmd run dev -- --host 127.0.0.1 --port 5174`로 지정하며 향후 CSRF origin도 함께 맞춘다. Node 불일치는 INSTALLATION.md로 해결한다.

별도 frontend 터미널 또는 dev를 Ctrl+C한 뒤 `npm.cmd run build`. dist 생성/성공 메시지가 정상이다. preview는 배포 API 프록시가 아니고 node_modules/dist는 Git 제외다.

## 7. 최소 API 연결 확인

루트에서 실행한다. key_check.py는 **키 존재 여부**만 확인한다. 전체 dart/ai/rag 실험은 매일 실행하지 않는다. 이전 캐시는 본인 키의 인증 성공 증거가 아니다. 다음 소규모 절차는 이번 문서 단계에서 미실행이며 이전 검증 결과와 구분한다.

### OpenDART 1회: 기존 Client 재사용

임시 캐시를 사용해 기존 성공 캐시를 새 인증 성공으로 세지 않는다. 출력은 상태와 기업 코드뿐이다.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new()
@'
import os, sys, tempfile
from pathlib import Path
from dotenv import load_dotenv
sys.path.insert(0, 'scripts')
from dart_api_check import Client, CheckError
load_dotenv('.env')
key = os.getenv('DART_API_KEY', '').strip()
if len(key) != 40:
    print('DART_API_KEY missing/invalid; value hidden')
    raise SystemExit(1)
try:
    with tempfile.TemporaryDirectory() as directory:
        r = Client(key, Path(directory)).get('company.json', {'corp_code':'00106623'}, 'company.json')
        print('status:', r.get('status'), 'corp_code:', r.get('corp_code'))
except CheckError as error:
    print(str(error))
    raise SystemExit(1)
'@ | .\backend\.venv\Scripts\python.exe -
```

정상은 status 000/corp_code 00106623. 010/011은 키 상태, 012는 IP, 020은 제한 확인. 키/전체 .env는 공유하지 않는다. 전체 dart_api_check는 fresh 환경에서 약 31회/15건 다운로드이므로 단순 키 검사에 사용하지 않는다.

### GMS 3개 작은 probe

.env 기준 BASE URL은 `/v1`이다. 현재 adapter는 root에서 Chat Completions, `/responses`로 끝나면 Responses를 선택한다. 이전 실제 성공은 **Responses 경로**였다. 아래는 .env를 변경하지 않고 프로세스 환경만 잠시 설정/복원해 검증 경로를 사용한다.

```powershell
$previousGmsBaseUrl = $env:GMS_BASE_URL
try {
    $env:GMS_BASE_URL = 'https://gms.ssafy.io/gmsapi/api.openai.com/v1/responses'
    .\backend\.venv\Scripts\python.exe scripts/gms_api_check.py --execute --protocol openai-compatible --max-calls 3
} finally {
    $env:GMS_BASE_URL = $previousGmsBaseUrl
}
```

정상은 plain_chat/json_schema/embedding success, dimensions=1536이다. 의도적으로 4번째 models 조회를 budget reached로 제외하므로 모델 목록 미확인을 키 오류로 해석하지 않는다. fresh clone은 최대 실제 3회이며 기존 cache가 있으면 재사용할 수 있다. 결과의 events.cache를 로컬로 확인한다. 키 변경 때문에 캐시/검증 파일을 지우지 않는다. 결과 JSON 전체에는 불필요 메타데이터가 있어 통째로 공유하지 않는다.

서비스 구현 시에는 root BASE URL+명시 Responses 호출로 adapter를 정리할 예정이며 이번에는 코드를 변경하지 않았다. GMS 401/403은 키·계정·경로, 404/500은 요청 주소/지원 API, 모델 오류는 계정 지원 모델, 429는 한도/크레딧을 확인한다. 전체 모델 목록은 이전에도 500이었다. 본인 공식 계정에서 사용량·잔액을 확인하고 자동 반복 호출을 피한다.

pgvector_validation.py는 similarity_vectors.json과 similarity_inputs.json이 필요하다. fresh clone에는 없으므로 위의 기본 SQL 확인까지만 하고, 승인 demo/의도적 AI 실험으로 실제 벡터를 확보한 뒤 추가 검증한다. 3차원 SQL 환경 검사와 실제 1536차원 GMS 벡터 호환성 검사는 다른 항목이다.

## 8. 공통 데이터·오프라인 테스트

현재 clone+migrate는 기본 auth 테이블/확장을 만들 뿐 기업 업무 데이터를 적재하지 않는다. data/raw·processed는 Git 제외다. 공통 seed manifest/upsert는 [DATA_PIPELINE.md](DATA_PIPELINE.md)의 **향후 구현**이다. load_demo/수집 Management Command를 지금 실행하면 안 된다. 담당자가 제공한 원문/seed는 해시·버전을 확인하고 로컬 DB는 자동 동기화되지 않음을 기억한다.

현재 가능한 오프라인 테스트(네트워크/DB 불필요):

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/config/tests
.\backend\.venv\Scripts\python.exe -m unittest discover -s scripts -p "test_*.py"
```

이전 기록은 설정 3개/scripts 16개 통과다. 팀원은 본인 결과를 확인해야 하며 pytest는 아직 미설치/미설정이다. 승인 후 의존성 MR에서 추가한다.

## 9. 최종 체크리스트

직접 확인한 항목만 체크한다. 미구현 기능은 환경 오류가 아니라 개발 대기다.

- [ ] Windows/CPU/메모리/메인보드·지원 상태 확인
- [ ] CPU 가상화 사용
- [ ] WSL 2 설치
- [ ] 필요한 Windows 재부팅
- [ ] WSL/커널 버전·기본 2 확인
- [ ] Docker Desktop/Engine running
- [ ] Hello from Docker! 성공
- [ ] Git 설치·계정 설정·인증
- [ ] VS Code 설치
- [ ] Python 3.12.10
- [ ] Node 24.18.0/npm 11.16.0
- [ ] 공유 완료된 저장소 clone·브랜치 확인
- [ ] .env 개인 설정·Git 제외
- [ ] PostgreSQL/Volume
- [ ] 가상환경 생성
- [ ] Python 의존성·pip check
- [ ] 기존 migration 적용
- [ ] pgvector 확장·SQL 연산
- [ ] Django 서버 응답
- [ ] Vue 의존성·빌드
- [ ] Vue 서버 응답
- [ ] Vite→Django 연결
- [ ] OpenDART 실제 최소 연결(캐시 구분)
- [ ] GMS LLM/구조화 실제 연결(캐시 구분)
- [ ] 임베딩 1536차원
- [ ] 프로젝트 개발 환경 전체 기동
- [ ] 기능 구현 후 별도로 인증→검색→추천→근거→RAG 전체 흐름 확인

완료 후 DAILY_WORKFLOW.md를 따른다. 문제 공유는 명령·현재 폴더·버전·오류 코드만, 키/암호/전체 환경 파일은 제외한다.
