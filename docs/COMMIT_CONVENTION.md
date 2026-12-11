# 커밋 컨벤션과 MR 규칙

[팀 개발 안내로 돌아가기](../START_HERE.md)

형식은 **`type: [기능 ID] 한 일`**, 기능 ID가 없는 환경/문서는 생략 가능하다. 한 기능의 API·화면·테스트·계약을 리뷰 가능한 크기로 묶는다. 줄 하나마다 또는 관계없는 기능을 전부 한 번에 커밋하지 않는다.

커밋 제목은 영어, 본문은 한국어로 작성한다. 예: `feat: [IR-AUTH-01] implement JWT authentication`. 본문에는 변경 이유·실제 검증 결과·남은 제한을 적는다. 아래 한국어 제목 예시는 작업 유형 설명용이며 실제 제목은 영어로 작성한다.

| type | 언제 사용 | 예 |
|---|---|---|
| feat | 새 기능 | `feat: [IR-COMP-01] 기업 검색 API와 목록 연결` |
| fix | 잘못된 동작 수정 | `fix: [IR-COMM-01] 타인 게시글 수정 차단` |
| docs | 문서·설계 설명 | `docs: 기업 응답의 공시 기준일 설명 보완` |
| refactor | 동작을 유지한 코드 정리 | `refactor: 추천 근거 조회 함수 분리` |
| test | 테스트 추가/수정 | `test: [IR-RAG-01] 범위 밖 인용 차단 확인` |
| chore | 의존성·설정·개발 도구 | `chore: Vue Router 버전 고정` |
| style | 공백·포맷만 | `style: 회사 조회 코드 들여쓰기 정리` |

## 브랜치 운영

2026-12-11부터 개발 통합 기준은 **develop**이다. master의 초기 모델·문서를 develop으로 합친 `939e7c4`부터 기능 개발을 시작한다. **최신 develop → 기능 브랜치 → 기능 브랜치 push → develop 대상 MR → 상대 리뷰·merge** 순서로 작업한다. master/main·develop 직접 push는 금지한다. master 반영은 통합된 결과를 제출할 때 별도 MR로 진행한다.

브랜치 이름은 소문자 영문과 하이픈을 사용하고 기능 단위로 만든다. 한 사람이 모든 기능을 한 브랜치에서 끝내지 않는다. API와 해당 Vue 화면은 같은 기능 브랜치에 묶어도 된다. 서로 같은 기능을 동시에 맡으면 시작 전에 담당과 경로를 나눈다.

| 담당 | 브랜치 이름 | 범위·선행 작업 |
|---|---|---|
| 근우 | `feature/company-fixture` | 초기 기업 샘플·fixture, 팀 공통 조회 데이터 |
| 근우 | `feature/dart-collection` | OpenDART 수집 명령·중복/오류·원문 보존 |
| 근우 | `feature/report-parsing` | 보고서 파싱·출처 블록, 수집 이후 |
| 근우 | `feature/ai-structuring` | JSON 구조화·스키마/인용 검증, 파싱 이후 |
| 근우 | `feature/company-embedding` | 모델·차원 확인과 특징 임베딩 |
| 근우 | `feature/company-recommendation` | 과거 유사 기업·사업 후보 추천·근거 |
| 근우 | `feature/company-timeline` | 사업 변화·사례·출처 조회 |
| 근우 | `feature/company-rag` | 범위 검색·질의응답·인용 검증 |
| 예담 | `feature/company-search` | 기업 목록 API·검색·Vue 목록, 샘플 데이터 활용 |
| 예담 | `feature/auth-session` | 가입·로그인·로그아웃·세션/CSRF·화면 |
| 예담 | `feature/company-detail` | 기업 상세·보고서 목록·기본 화면 |
| 예담 | `feature/community-posts` | 게시글 CRUD·작성자 권한·화면 |
| 예담 | `feature/community-comments` | 댓글 CRUD·권한·화면, 게시글 이후 |
| 예담 | `feature/recommendation-ui` | 추천·타임라인·출처 화면, 대응 API 이후 |
| 예담 | `feature/rag-ui` | 질문·답변·출처·실패 화면, RAG API 이후 |
| 공통 | `fix/post-permission` 등 | 발견한 문제 이름으로 버그 수정 |
| 공통 | `docs/team-git-workflow` 등 | 문서 수정 목적에 맞게 명명 |

담당은 현재 역할에 따른 작업 시작안이다. 공통 모델을 바꿀 때는 먼저 공유하며 같은 앱의 migration은 한 번에 한 사람만 생성한다. 아직 시작하지 않은 브랜치를 미리 전부 생성하지 않는다.

## 1. 새 기능 시작

```powershell
git status
git fetch origin
git switch develop
git pull --ff-only origin develop
# 맡은 기능에 맞는 이름 하나 사용
git switch -c feature/company-search
```

이미 작업 브랜치라면 계속 사용한다. 새 작업 시에는 합의한 최신 기준 브랜치로 먼저 이동한 뒤 분기한다. 개인 변경을 덮어쓰는 reset/자동 stash/force를 사용하지 않는다.

로컬 develop이 아직 없다면 `git fetch origin` 후 `git switch -c develop --track origin/develop`을 처음 한 번만 실행한다. ff-only가 중단되거나 변경사항 때문에 switch/pull이 막히면 [충돌 해결 안내](GIT_WORKFLOW.md)를 따른다.

Git으로 받은 migration과 실제 DB 적용은 별개다. 새 migration이 있을 때 각자 DB에서 아래를 실행한다. 이미 적용된 migration은 다시 적용되지 않는다.

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
```

기존 DB의 연결 대상과 백업을 확인한 후 실행한다. `makemigrations`는 모델을 변경한 담당자만 실행하고 생성 파일을 코드와 함께 커밋한다. 공유된 migration을 각자 다시 만들지 않는다.

## 2. 작업 검증·커밋

```powershell
git diff
# 예시 파일 대신 이번에 실제 바꾼 파일만 선택. git add .를 습관적으로 쓰지 않음
git add backend/companies/views.py
git diff --cached --stat
git diff --cached
git commit -m "feat: [IR-COMP-01] 기업 검색 API 구현"
```

커밋 전 기능에 맞는 테스트·실행 확인을 한다. 확인하지 못한 항목과 이유도 MR에 적는다.

## 3. push 전 최신 코드 반영

기능 브랜치에서 변경을 커밋해 작업 트리를 정리한 뒤 실행한다.

```powershell
git fetch origin
# 같은 원격 기능 브랜치에 다른 사람이 커밋한 경우에만 먼저 병합
# git merge origin/feature/company-search
git merge origin/develop
# 충돌 해결 후 관련 테스트·실행 확인
git diff --check
git status
git push -u origin feature/company-search
```

여기서는 develop으로 이동하지 않는다. `git merge origin/develop`이 최신 통합 코드를 현재 기능 브랜치에 반영한다. 새 기능을 시작할 때의 pull과 같은 목적이며, 기능 커밋이 있어 이력이 갈라질 수 있으므로 merge를 사용한다. push 거절 시 다시 fetch하고 원격 기능 브랜치 변경을 병합·검증한다. 강제 push하지 않는다.

## 4. GitLab MR과 다음 작업

- Source는 방금 push한 기능 브랜치, Target은 **develop**으로 선택한다.
- 변경 목적·실제 동작·테스트 결과·API/모델 변경·남은 문제를 작성한다.
- 상대가 리뷰하고 충돌·검증 문제가 없으면 merge한다. 같은 브랜치의 열린 MR이 있으면 새로 만들지 않고 기존 MR을 확인한다. 후속 push는 기존 MR에 반영된다.
- 다음 작업은 `git switch develop` → `git pull --ff-only origin develop` → 새 기능 브랜치 생성 순서로 시작한다. 완료한 브랜치는 재사용하지 않는다.

팀원도 merge 이후 develop을 pull하고 새 migration이 있으면 자기 DB에 migrate한다. 다른 사람의 DB까지 자동 갱신되는 것은 아니다.

GitLab에서 대상 브랜치를 확인해 MR을 만들고 상대가 입력/응답·권한·실제 검증·migration/문서 누락을 리뷰한다. `.env`, 키, DB 파일, raw/processed, venv, node_modules를 올리지 않는다. 모델 변경이면 migration을 빼놓지 않는다. 파일 삭제·문서 정리도 diff에 이유를 쓴다.
