# 개발 환경 실행 — Docker DB·Django·Vue

[팀 개발 안내로 돌아가기](../START_HERE.md) · [DB/API 변경 안내](../START_HERE.md#change)

운영 이미지·별도 배포용 Compose·HTTPS 프록시는 [배포 공통 준비](DEPLOYMENT.md)를 참고한다. 아래 기본 Compose는 개발 DB만 실행한다.

**두 방식 모두 Django와 Vue는 로컬에서 실행한다. Docker가 맡는 것은 DB 하나뿐이다.** 지금 Compose에 Django/Vue 컨테이너는 없으므로 `docker compose up`만으로 웹 서비스가 켜지지 않는다. 아래는 실행 안내이며 이번 문서 정리에서 설치·DB 생성·migrate·서버 기동을 실행한 것은 아니다.

모든 PowerShell 명령은 `backend/manage.py`, `frontend/package.json`, `docker-compose.yml`이 있는 **개발 저장소 루트** 기준이다. `.venv` 직접 경로를 쓰므로 가상환경 활성화 정책을 바꿀 필요는 없다.

<details>
<summary>처음 받은 PC에서만: 가상환경·의존성·.env 준비</summary>

Python 3.12와 Node/npm을 먼저 설치하고 버전을 확인한다. 이 저장소 기록은 Python 3.12.10, frontend/.nvmrc는 Node 24.18.0이다. Docker 경로는 Docker Desktop/WSL을 설치·실행해야 한다. 설치된 도구를 매일 재설치하지 않는다.

```powershell
py -3.12 --version
node --version
npm.cmd --version
# backend/.venv가 없을 때만 생성
py -3.12 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Push-Location frontend
npm.cmd ci
Pop-Location
```

`.env`가 없으면 `.env.example`을 복사해 로컬 편집한다. 기존 `.env`는 덮어쓰지 않는다. Django 키·DB 비밀번호는 본인 비밀값을 사용하고 DART/GMS도 본인 계정 값으로 설정한다. 비밀값을 화면 캡처·커밋·채팅에 올리지 않는다. 일상 기동에는 과금되는 GMS 실험을 실행할 필요가 없다.

| 환경변수 | 의미 |
|---|---|
| DJANGO_SECRET_KEY / DJANGO_DEBUG | 로컬 서명 키 / 로컬 True. 배포에서는 False |
| DB_NAME / DB_USER / DB_PASSWORD | 연결할 개인 DB·사용자·비밀번호 |
| DB_HOST / DB_PORT | 두 방식 모두 보통 127.0.0.1, 실제 실행한 DB 포트 |
| DART_API_KEY / GMS_KEY | 백엔드에서만 사용하는 비밀키 |
| GMS_BASE_URL | 기존 .env 주소 유지. 요청 adapter의 Responses/Chat 경로와 함께 확인하며 문서 정리 때문에 값을 바꾸지 않음 |
| LLM_MODEL / EMBEDDING_MODEL | 기존 검증 gpt-6-luna / text-embedding-3-small. 현재 계정 지원/크레딧은 별도 확인 |

`git check-ignore .env`는 .env가 제외되는지, `git ls-files .env`는 추적 중인지 확인한다. 뒤 명령은 출력이 없어야 한다. DB_HOST에 `db`를 쓰는 것은 Django도 같은 Compose 네트워크에 있을 때이며 현재 구성은 해당하지 않는다.

</details>

### A. Docker로 DB 켜기

1. Docker Desktop을 열고 Engine running을 기다린다.
2. 루트 터미널에서 DB를 켠다.

```powershell
docker compose config --quiet
docker compose up -d --wait db
docker compose ps
```

db가 healthy면 아래 공통 Django/Vue 단계를 진행한다. 이미지·DB 계정·포트는 Compose와 개인 .env가 기준이다. 기존 DB volume의 암호는 .env만 바꾼다고 변경되지 않는다. 5432를 로컬 PostgreSQL이 쓰면 중지 대상을 임의로 고르지 말고 Compose의 DB_PORT를 다른 값으로 정해 Django와 함께 맞춘다.

### B. Docker 없이 로컬 PostgreSQL로 DB 켜기

로컬 PostgreSQL 16과 **같은 서버용 pgvector**가 필요하다. `pip install pgvector`는 Python 연동 패키지이며 PostgreSQL 서버 확장 설치를 대신하지 않는다. 기존 검증 기록은 PostgreSQL 16.16/확장 0.8.7이다. 다른 버전이 있으면 호환성·벡터 연산을 확인한 뒤 팀 기준으로 기록한다. 이 경로는 이번 PC에서 실제 실행하지 않았다.

Windows에 PostgreSQL 서비스가 이미 있다면 상태부터 조회한다.

```powershell
Get-Service -Name 'postgresql*'
# 중지 상태인 본인 PostgreSQL 16 서비스의 정확한 이름을 확인한 뒤
# 관리자 PowerShell에서 필요할 때만 실행(아래는 흔한 서비스명 예시)
Start-Service -Name 'postgresql-x64-16'
```

새 설치라면 PostgreSQL 설치 관리자에서 서버·명령줄 도구를 설치하고 관리 비밀번호/포트를 본인이 정한다. pgvector는 서버 설치 폴더에 확장 파일이 있어야 한다. Windows 공식 설치 경로는 Visual Studio C++ 도구·관리자 x64 Native Tools Prompt에서 팀이 선택한 pgvector 소스를 해당 PostgreSQL로 빌드하는 방식이다. 이미 설치됐으면 빌드하지 않는다.

<details>
<summary>pgvector 서버 확장을 직접 빌드해야 하는 경우</summary>

[pgvector Windows 공식 안내](https://github.com/pgvector/pgvector#windows)를 따른다. **다음은 PowerShell이 아니라 x64 Native Tools Command Prompt의 CMD 구문**이다. PostgreSQL 설치 경로와 내려받은 팀 선택 버전을 확인한다. 최신 버전으로 자동 교체하지 않는다.

```cmd
set "PGROOT=C:\Program Files\PostgreSQL\16"
REM 내려받은 pgvector 소스 폴더로 이동한 뒤
nmake /F Makefile.win
nmake /F Makefile.win install
```

컴파일/설치가 불가능하면 PostgreSQL만 설치한 상태를 벡터 DB 준비 완료로 보지 않는다. 팀과 Docker 경로 또는 사용할 수 있는 동일 구성 DB 환경을 정한다. SQLite로 바꿔 벡터 기능을 생략하지 않는다.

</details>

처음이고 DB가 없을 때만 관리자 계정으로 `psql`에 연결해 개인 개발 DB를 준비한다. 아래 사용자/DB명은 `.env.example` 예시이며 본인 .env와 일치시킨다. **이미 존재하면 CREATE를 반복하지 않는다.**

```powershell
# psql이 PATH에 없으면 PostgreSQL 설치 경로의 bin/psql.exe 사용
psql -h 127.0.0.1 -p 5432 -U postgres -d postgres
```

연결한 psql 안에서 입력하는 SQL/psql 명령:

```sql
CREATE ROLE radar_user LOGIN;
\password radar_user
CREATE DATABASE industry_radar OWNER radar_user;
\connect industry_radar
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extversion FROM pg_extension WHERE extname='vector';
\quit
```

비밀번호는 `\password`의 비공개 입력으로 설정하고 .env에만 기록한다. 확장은 올바른 개인 개발 DB에서 관리자가 한 번 생성한다. 이어서 .env의 DB_HOST/PORT/NAME/USER/PASSWORD를 이 DB와 맞춘다. 이미 vector가 있으면 기존 `0001_enable_vector` migration은 확장 존재를 처리할 수 있지만, 권한/버전은 실제 확인한다.

### 공통: Django와 Vue 켜기

DB가 준비되고 공유받은 migration의 적용 계획을 확인한 뒤 **터미널 1**:

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
# 새로 받은 migration이 있을 때, 적용 대상/백업 확인 후
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

**터미널 2**를 루트에서 새로 열기:

```powershell
Set-Location frontend
# 최초이거나 package-lock/package.json 변경을 받은 때만 npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

Vite가 표시한 주소(보통 `http://127.0.0.1:5173/`)로 접속한다. API는 `/api/...` 상대 경로로 Django 8000에 프록시된다. localhost와 127.0.0.1을 섞지 않고, 포트를 바꾸면 프록시/CSRF 설정도 함께 확인한다. 현재는 제목 화면·빈 업무 URL 상태다. 200 HTML을 기업 JSON API 성공으로 착각하지 않는다. `/admin/`도 아직 등록되지 않았다.

DB 연결·vector 확인은 Django 경로로 두 방식 공통 실행할 수 있다(읽기 조회).

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py shell -c "from django.db import connection; c=connection.cursor(); c.execute('SELECT 1'); print(c.fetchone()); c.execute('SELECT extversion FROM pg_extension WHERE extname=%s',['vector']); print(c.fetchone()); c.close()"
```

`(1,)`·확장 버전이 나와야 한다. `check`만 통과하고 DB 접속 실패면 환경 기동 완료가 아니다. Docker DB와 로컬 DB는 **서로 다른 데이터 저장소**다. .env를 바꾸면 연결 대상만 바뀌며 데이터가 이동하지 않는다.

### 종료·오류 확인

- Django/Vue 터미널은 각각 Ctrl+C. 직접 python.exe 실행 방식은 deactivate가 필요 없다.
- Docker 사용: 루트에서 `docker compose stop db`. 데이터 volume은 남긴다. 일반 종료에 `down -v`/volume prune을 쓰지 않는다.
- 로컬 DB 사용: 웹 서버만 종료하고 PostgreSQL 서비스는 유지해도 된다. 직접 멈출 때만 관리자 PowerShell에서 본인의 정확한 서비스명으로 Stop-Service. 다른 프로젝트가 쓰는 DB를 임의 종료하지 않는다.
- DB 미연결: Docker healthy 또는 로컬 서비스 상태 → 실제 포트 → .env 대상/계정 → pgvector 설치 순서로 확인한다.
- Python 모듈 없음: backend/.venv의 Python으로 실행했는지 확인한다. 프론트 의존성 없음: frontend에서 `npm.cmd ci`.
- 운영 배포/HTTPS/도메인·외부 접속 보안은 별도 작업이다. 이 개발 서버를 공개 운영 서버로 취급하지 않는다.

### 완료 확인

관련 변경의 검증 예시(읽기/오프라인 검사이며 업무 API 테스트를 대신하지 않음):

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/config/tests -p 'test_*.py'
.\backend\.venv\Scripts\python.exe -m unittest discover -s scripts -p 'test_*.py'
Push-Location frontend
npm.cmd run build
Pop-Location
```

기능을 구현한 뒤에는 그 기능의 API/권한·Vue 사용 흐름도 별도 확인한다. GMS/DART 전체 실험을 일상 시작마다 실행하지 않는다.

- [ ] DB 연결·vector 확인
- [ ] 받은 migration 적용·showmigrations 확인
- [ ] Django와 Vue 실행
- [ ] 기능 구현 후 실제 API JSON·화면 연결 확인
- [ ] 오늘 바꾼 DB/API와 문서·Vue·seed 버전 공유

참고: [Compose up](https://docs.docker.com/reference/cli/docker/compose/up/) · [Compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/) · [Django migrations](https://docs.djangoproject.com/en/5.2/topics/migrations/). Docker 경로는 기존 검증 기록이 있고, 오늘 재기동한 것은 아니다. 로컬 PostgreSQL 경로는 실행 안내이며 검증 완료를 주장하지 않는다.

## DB 변경 전 백업

다른 PC로 이전할 때는 [DB 백업·새 DB 복원 안내](DB_TRANSFER.md)를 따른다. 자동 스크립트는 기존 DB를 덮어쓰지 않고 새 이름에만 복원한다.

<details>
<summary>기존 데이터가 있을 때: 변경 전 백업 예시</summary>

개인 DB를 백업하는 안내이며 자동 실행하지 않는다. DB명/계정/포트를 본인 .env와 맞추고, 백업에도 민감 데이터가 있을 수 있으므로 Git에 올리지 않는다. 아래 `temp/`는 이 저장소에서 Git 제외다. 이름을 매번 다르게 만들어 이전 백업을 덮어쓰지 않는다.

```powershell
New-Item -ItemType Directory -Path .\temp\backups -Force | Out-Null
$radarBackupName = 'industry-radar-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump'
```

Docker DB는 컨테이너 안에서 바이너리 파일을 만든 뒤 복사한다. PowerShell `>`로 바이너리 출력을 저장하지 않는다.

```powershell
# 본인 DB_USER/DB_NAME과 다르면 수정
docker compose exec -T db pg_dump -U radar_user -d industry_radar -Fc -f /tmp/industry-radar-before.dump
# 위 명령이 성공했는지 확인한 뒤
docker compose cp db:/tmp/industry-radar-before.dump ".\temp\backups\$radarBackupName"
```

Docker가 없는 로컬 DB는 같은 서버의 pg_dump를 사용한다.

```powershell
pg_dump -h 127.0.0.1 -p 5432 -U radar_user -d industry_radar -Fc -f ".\temp\backups\$radarBackupName"
```

오류 없이 끝났는지와 파일을 확인한다. 백업 파일 존재만으로 복구 성공을 보장하지 않으므로 중요한 변경 전에는 별도 테스트 DB에 복원해 확인한다. 실제 개발 DB에 무작정 pg_restore하거나 초기화하지 않는다. 백업은 Django의 모델/migration 파일을 대신하지 않으므로 코드 기준 커밋도 같이 기록한다.

</details>
