# 매일 개발 시작·종료

최초 설치는 INSTALLATION.md, clone 이후 최초 설정은 SETUP.md다. 아래는 팀원이 직접 실행할 절차이며 이번 문서 단계에서 실행한 기록이 아니다. 일반 PowerShell/관리자 불필요, 본인이 clone한 `finalpjt` 루트 기준이다.

## 1. 시작: Docker → 코드 → DB → 두 서버

1. 시작 메뉴에서 Docker Desktop을 열고 Engine running을 기다린다. `docker info`가 Server 정보를 보여야 한다. WSL 설치/hello-world를 매일 반복하지 않는다.
2. PowerShell에서 본인 프로젝트를 열고 현재 상태를 확인한다.

```powershell
Set-Location ([Environment]::GetFolderPath('Desktop'))
Set-Location finalpjt
code .
git status --short
git branch --show-current
```

3. master/develop에서 기능을 수정하지 않는다. 변경이 남아 있으면 소유 작업을 확인하고 필요한 파일을 검토·커밋한 후 갱신한다. 자동 stash/reset/force로 지우지 않는다. 팀의 develop이 공유된 뒤, 깨끗한 개인 feature/fix/docs/refactor 브랜치에서:

```powershell
git fetch origin
git merge origin/develop
```

충돌 시 표시된 파일을 열어 양쪽 변경 의미를 확인하고 상대와 해결한다. DB migration 충돌은 DEVELOPMENT_PLAN.md의 소유자에게 먼저 알린다. 아직 origin/develop이 없으면 새로 만들지 말고 기준선 공유를 기다린다. 새 작업 브랜치는 깨끗한 최신 develop에서 생성한다.

4. 루트에서 DB를 실행한다.

```powershell
docker compose up -d --wait db
docker compose ps
```

healthy가 아니면 서버를 먼저 실행하지 말고 로그/포트/.env를 확인한다. 원문/검증 결과/로컬 DB는 Git fetch로 자동 동기화되지 않는다.

5. 가상환경을 활성화하거나 직접 Python 경로를 사용한다. **직접 경로 방식(루트)**:

```powershell
.\backend\.venv\Scripts\python.exe --version
# requirements 변경을 받은 경우에만 설치
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
# 새 migration이 있으면 반드시 적용; 이미 적용됐다면 변경 없음
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

활성화 방식은 backend에서 `.\.venv\Scripts\Activate.ps1`, Git Bash는 `source .venv/Scripts/activate` 후 `python manage.py …`다. 정책 오류는 SETUP.md대로 직접 경로를 사용한다. 설치를 매일 무조건 할 필요는 없고 migration 파일이 바뀐 때 적용한다. 가상환경 생성/makemigrations는 일상 기동 명령이 아니다.

6. **새 터미널**을 루트에서 열고 Vue를 실행한다.

```powershell
Set-Location frontend
# package-lock/package.json 변경을 받은 경우에만 실행
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

7. 표시된 Vite 주소와 Django 8000 응답을 확인한다. 현재 초기 코드에서는 제목/초기 Django 화면이 정상이고 업무 API는 아직 미구현이다. 기능 구현 후에는 로그인·회사 선택·추천·근거·RAG 흐름까지 확인한다. HTTP 200 HTML을 업무 JSON API 성공으로 세지 않는다.

## 2. 작업 중

- 자기 기능의 API/화면/테스트를 작은 단위로 진행한다. 계약·공통 모델·설정 변경은 상대에게 먼저 공유한다.
- .env/raw/processed/venv/node_modules가 staging에 없는지 확인한다. API 키·전체 GMS 응답/설정은 채팅에 붙이지 않는다.
- GMS/DART 전체 검증은 환경 기동이 아니다. 필요할 때만 SETUP.md의 최소 probe를 실행하고 캐시·usage를 확인한다.
- seed 버전이 바뀌면 DATA_PIPELINE.md의 승인된 적재 절차를 따른다(현재 미구현). DB를 삭제해 맞추지 않는다.
- 최신 migration을 받은 팀원은 migrate만 실행한다. 생성은 모델 소유자가 해당 변경 MR에서 한다.

## 3. 종료: 서버 → 가상환경 → DB → Desktop

1. Vue 터미널에서 Ctrl+C. 프롬프트가 돌아오면 종료다.
2. Django 터미널에서 Ctrl+C. 활성화했을 때만 `deactivate`한다. 직접 python.exe 방식은 비활성화가 필요 없다.
3. 루트 PowerShell에서:

```powershell
docker compose stop db
docker compose ps
git status --short
git diff --stat
git check-ignore .env
```

4. 컨테이너가 멈춘 뒤 Docker Desktop 트레이 메뉴의 Quit/종료를 선택할 수 있다. 다른 WSL 작업이 있다면 모두 종료되는 wsl --shutdown은 일상 종료에 쓰지 않는다.
5. 필요한 변경을 검토하고 아래 절차로 저장한다. DB는 Volume에 남아 다음 날 up으로 다시 시작한다. down도 Volume은 보존하지만 일상은 stop이면 충분하다. **down -v/volume prune/DB·migration 파일 삭제는 하지 않는다.**

## 4. commit·push·MR(필요할 때 팀원이 직접)

이 절은 사용자에게 명시적으로 요청받기 전 agent가 실행해도 된다는 뜻이 아니다. 본인 변경을 확인한 뒤 VS Code Source Control에서 파일별 diff를 보고 필요한 파일만 stage한다. .env/data/raw/data/processed 등이 보이면 중단하고 ignore/추적 상태를 확인한다. `git add .`를 습관적으로 쓰지 않는다.

```powershell
git diff --cached --stat
git diff --cached
# 위 결과를 검토한 후 실제 변경에 맞게 메시지를 수정
git commit -m "feat: 기업 검색 기능 추가"
```

현재 브랜치를 확인한 뒤 개인 작업 브랜치에만 push한다.

```powershell
$workBranch = git branch --show-current
if ($workBranch -notmatch '^(feature|fix|docs|refactor)/') { throw '개인 작업 브랜치에서만 push하세요.' }
git push -u origin $workBranch
```

GitLab에서 develop 대상 MR을 열고 변경 이유·API/DB 영향·실행한 테스트/미실행 사유·화면 확인 결과를 적는다. 상대 리뷰 후 병합한다. 매일 반드시 불완전한 코드를 통합하라는 뜻은 아니다. 배포 master 반영은 통합/배포 MR로 한다. 원격 설정 변경·강제 push·다른 사람 브랜치 수정은 하지 않는다.

현재 검토용 공유 브랜치는 `feature/dev-environment`다. develop 및 기능 브랜치 운영은 설계 승인 후 시작한다.
