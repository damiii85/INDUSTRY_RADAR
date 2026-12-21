# Docker DB를 다른 PC로 옮기기

DB를 복사해서 각 PC에서 독립적으로 사용하는 방법이다. 이후 변경은 자동 동기화되지 않는다. 기존 집 PC의 500건 이상 DB를 더 작은 백업으로 교체하지 않는다. DB 포트를 인터넷에 공개할 필요가 없다.

## 1. 보내는 PC: 백업

Docker Desktop과 기존 DB 컨테이너가 실행된 상태에서 저장소 루트에서 실행한다. Python 3.10 이상만 필요하며 추가 패키지는 없다.

```powershell
python scripts/docker_db_transfer.py backup
```

`temp/backups/industry-radar-날짜.dump`에 PostgreSQL custom archive를 만든다. 기존 파일이 있으면 중단하며, 실패한 부분 백업은 제거한다. `.env` 대신 컨테이너 내부의 DB명과 계정을 사용한다. 여러 컨테이너가 있거나 Compose 프로젝트명이 다르면 다음처럼 대상을 지정한다.

```powershell
docker ps --format "table {{.Names}}\t{{.Image}}"
python scripts/docker_db_transfer.py --container industry-radar-db-1 backup
Get-FileHash .\temp\backups\실제백업.dump -Algorithm SHA256
git rev-parse HEAD
```

백업, 해시, 코드 커밋을 함께 전달한다. DB에는 계정·게시글 등도 포함되므로 신뢰하는 팀원에게만 암호화된 수단으로 전달한다. Git이나 팀 공개 채팅에 업로드하지 않는다. 비밀번호/API 키가 있는 `.env`는 별도 보안 전달한다.

DB에는 원문 파일의 경로만 저장된다. 재파싱과 원문 검증까지 이어 하려면 `data/raw/`도 상대 경로 그대로 별도 복사한다. 받는 PC에 같은 경로의 파일이 있으면 먼저 별도 보존하고, 충돌 파일을 무조건 덮어쓰지 않는다. DB 백업만으로 원문 파일이 옮겨지지는 않는다.

## 2. 받는 PC: 기존 DB 먼저 보존

```powershell
git status
git fetch origin
# 로컬 변경을 보존한 뒤 팀이 정한 실제 브랜치로 switch/pull 한다.
python scripts/docker_db_transfer.py backup
```

위 백업은 기존 DB가 있는 PC에서 먼저 실행한다. 새 PC라면 `.env.example`을 참고해 `.env`를 새로 만들고 DB_NAME/DB_USER/DB_PASSWORD를 설정한다. 기존 `.env`를 복사본으로 덮어쓰지 않는다. Django가 호스트에서 실행될 때 DB_HOST는 `127.0.0.1`, DB_PORT는 기본 `5432`다. 기존 volume의 계정/암호는 `.env`를 수정한다고 바뀌지 않는다.

```powershell
docker compose up -d db
docker compose ps
Get-FileHash .\temp\backups\전달받은백업.dump -Algorithm SHA256
```

Docker Desktop, 저장소의 PostgreSQL 16+pgvector 이미지, Python/프론트 환경은 [로컬 실행 안내](LOCAL_SETUP.md)를 따른다. 보내는 PC와 받는 PC의 해시가 같아야 한다. Docker가 `.env`의 특정 행 오류를 내면 해당 행을 로컬 편집기에서 확인한다. `.env` 내용이나 비밀값을 로그에 붙이지 않는다.

## 3. 기존 DB와 다른 새 이름으로만 복원

신뢰하는 출처의 백업만 사용한다. 백업에는 실행 가능한 SQL이 들어갈 수 있다.

```powershell
python scripts/docker_db_transfer.py restore .\temp\backups\전달받은백업.dump --database radar_import_home_20261222
```

컨테이너 안에 별도 DB를 생성한다. `radar_import_`로 시작하는 새 이름만 허용하고, 같은 이름의 DB가 이미 있으면 복원을 중단한다. 기존 DB 삭제나 `--clean`은 사용하지 않는다. 복원 오류가 발생하면 새 DB를 남기며 기존 DB는 교체하지 않는다. 다른 새 이름으로 재시도하기 전에 원인을 확인한다. 목록 검사는 실제 복원 성공을 대신하지 않는다.

복원 성공 후 `.env`의 **DB_NAME만** 새 이름으로 바꾸고 다음을 실행한다. 원래 DB_NAME을 별도로 기록한다. Compose의 POSTGRES_DB는 초기 volume 생성용이며, 기존 volume에서는 DB_NAME 변경으로 DB가 자동 생성되거나 이름이 바뀌지 않는다.

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
.\backend\.venv\Scripts\python.exe backend/manage.py shell -c "from companies.models import Company; from industry_radar.models import BusinessReport, DocumentChunk; print('companies=', Company.objects.count(), 'reports=', BusinessReport.objects.count(), 'chunks=', DocumentChunk.objects.count())"
```

원본 PC에서도 같은 조회를 실행해 건수를 비교하고, 로그인·기업 비교·출처·RAG를 확인한다. 새 DB를 선택한 이후 백업 스크립트는 실행 중인 컨테이너의 POSTGRES_DB를 사용하므로 컨테이너 설정이 새 이름을 반영했는지 확인한다. 이전 DB로 돌아가려면 `.env`의 DB_NAME을 원래 값으로 복구하고 Django를 재시작한다. DB끼리 수집 결과를 합치는 기능은 포함하지 않는다.

일상 종료는 `docker compose stop db`를 사용한다. `down -v`나 volume prune으로 기존 데이터를 지우지 않는다.
