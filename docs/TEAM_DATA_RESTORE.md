# 팀원 데이터 백업 복원

## 받을 파일

2026-12-21 백업 이름은 `industry-radar-team.zip`이다. 기업 원장 120,359건, 공시 57건, 재무 스냅샷 103건, 운영 지표 22건, 공개 사례 7건과 공시 원문을 포함한다. 별도 PostgreSQL DB에서 복원과 57개 원문 SHA256 일치를 확인했다. 계정·세션·API 키는 각자 설정한다.

현재 백업 파일은 작성자 PC의 `temp/backups/latest-20261221-133322/industry-radar-team.zip`에 있다. GitLab 첨부 업로드는 인증 API가 401을 반환해 완료되지 않았다. 작성자가 팀원용 ZIP을 팀 채팅·파일 전송으로 전달하고, 팀원은 다운로드한 뒤 아래 순서로 복원한다. Git으로 코드를 받아도 로컬 Docker 데이터가 전송되지는 않는다. 전체 개인용 DB 백업은 같은 경로의 `private/full-database.dump`에 있다. 팀원에게는 팀원용 ZIP을 전달한다.

팀원용 ZIP의 SHA256은 `269CE09700D712AA25AC680B5571AE539C74A3687ED0DCB6D089C330965F7BAA`다. 다운로드한 파일을 확인한다.

```powershell
Get-FileHash .\industry-radar-team.zip -Algorithm SHA256
Expand-Archive -LiteralPath .\industry-radar-team.zip -DestinationPath .\team-data
```

## 코드와 환경 준비

기업 비교 기능은 develop에 병합됐다. 기존 로컬 작업을 보존한 뒤 최신 코드를 받는다.

```powershell
git status
git fetch origin
git switch develop
git pull --ff-only origin develop
```

작업 중인 파일이 있거나 fast-forward가 불가능하면 [Git 안내](GIT_WORKFLOW.md)를 따라 먼저 정리한다. 2026-12-21 확인 기준은 `107c6f0`이며, 이후 최신 커밋이 있어도 같은 절차로 확인한다. 이 변경에는 `accounts/0004`와 `industry_radar/0007`, `0008` 마이그레이션이 포함된다. 최신 develop에는 비교 보고서 저장 `benchmark/0002`와 게시글 스크랩 `industry_radar/0009`도 추가됐다.

Python 환경·프런트 의존성·개인 `.env`는 [로컬 실행 안내](LOCAL_SETUP.md)를 따른다. DB만 Docker Compose로 실행한다. 기존 `.env`에는 본인 DB 사용자·비밀번호와 GMS 설정을 유지한다.

## 새 DB에 복원

ZIP을 프로젝트 루트의 `team-data` 폴더에 풀면 `team-data/industry-radar.dump`와 `team-data/data/raw/dart`가 있어야 한다. 아래 PowerShell 명령은 프로젝트 루트에서 한 줄씩 실행한다. 각 명령 성공을 확인한 뒤 다음 명령으로 진행한다.

```powershell
docker compose up -d --wait db
docker compose cp .\team-data\industry-radar.dump db:/tmp/industry-radar-team.dump
docker compose exec -T db sh -c 'createdb -U $POSTGRES_USER -T template0 industry_radar_team_20261221'
docker compose exec -T db sh -c 'pg_restore -U $POSTGRES_USER -d industry_radar_team_20261221 --no-owner --no-acl --single-transaction /tmp/industry-radar-team.dump'
```

동일한 DB 이름이 이미 존재하면 새 이름으로 `createdb`와 `pg_restore`의 DB 이름을 맞춘다. 복원 대상은 새로 생성한 빈 DB다. 기존 DB와 Docker 볼륨은 보존한다.

`team-data/data/raw/dart`를 프로젝트의 `data/raw/dart`로 복사한다. 파일이 이미 있으면 SHA256을 비교해 일치하는 파일을 재사용한다. 원문 ZIP은 공시 근거 검증에 필요하다.

개인 `.env`의 `DB_NAME`을 복원한 DB 이름으로 변경한다.

```dotenv
DB_NAME=industry_radar_team_20261221
```

`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`는 본인 Docker 연결 설정을 사용한다. 환경변수로 별도 설정한 `DB_NAME`이 있으면 `.env`와 일치시키고 Django를 재시작한다.

## 검증과 실행

아래 명령의 Python 경로는 [로컬 실행 안내](LOCAL_SETUP.md)처럼 본인 가상환경을 사용한다.

```powershell
python backend/manage.py check
python backend/manage.py migrate --plan
```

백업은 `accounts/0004`, `industry_radar/0008`까지 반영돼 있다. 최신 develop으로 실행하면 `benchmark/0002`, `industry_radar/0009`가 적용 대기로 나온다. 내용을 확인하고 추가 마이그레이션을 적용한다.

```powershell
python backend/manage.py migrate
python backend/manage.py showmigrations
```

```powershell
python backend/manage.py shell -c "from companies.models import Company; from industry_radar.models import BusinessReport; print(Company.objects.count(), BusinessReport.objects.count())"
python backend/manage.py runserver 127.0.0.1:8000
```

수량은 `120359 57`이다. 별도 터미널에서 프런트엔드를 실행한다.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

새 DB에서 회원가입하고 마이페이지의 **내 기업**에 **매그나칩반도체**를 검색·등록한다. 기업 비교에서 **SK하이닉스**를 검색·선택하고 두 기업을 비교한다. 공통 연도는 2022–2025년이며, 매그나칩은 별도 감사보고서 기준이다. 2021년 원문은 확보했으나 XML 구조 검증에서 수치 반영이 보류됐다.

로그인 후 공개 공시의 GMS 전송에 동의하고 **두 기업 비교**를 실행한다. 선택한 두 기업에 보고서가 있으면 비교 결과에서 AI 전략 분석이 이어진다. GMS 키·모델 접근 권한은 팀원 계정을 사용한다. 데이터의 부족 상태와 회계 작성 기준 차이는 화면에 표시된다. 과거 개발 PC의 587건 전체 공시와 현재 시연 백업 57건은 각각 다른 수집 범위다.
