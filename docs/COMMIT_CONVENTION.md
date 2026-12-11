# 커밋 컨벤션과 MR 규칙

[팀 개발 안내로 돌아가기](../START_HERE.md)

형식은 **`type: 한 일`**이다. type만 영어, 제목 설명과 본문은 한국어로 작성한다. 기능 ID와 Jira 작업 번호는 본문에 기록한다. 한 기능의 API·화면·테스트·계약을 리뷰 가능한 크기로 묶는다. 줄 하나마다 또는 관계없는 기능을 전부 한 번에 커밋하지 않는다.

예: `feat: JWT 회원가입 및 로그인 구현`. 본문에는 관련 Jira 작업·기능 ID(있는 경우), 변경 이유·실제 검증 결과·남은 제한을 적는다. 기존 영어 제목 커밋은 다시 쓰지 않는다.

| type | 언제 사용 | 예 |
|---|---|---|
| feat | 새 기능 | `feat: 기업 검색 API와 목록 연결` |
| fix | 잘못된 동작 수정 | `fix: 타인 게시글 수정 차단` |
| docs | 문서·설계 설명 | `docs: 기업 응답의 공시 기준일 설명 보완` |
| refactor | 동작을 유지한 코드 정리 | `refactor: 추천 근거 조회 함수 분리` |
| test | 테스트 추가/수정 | `test: 범위 밖 인용 차단 확인` |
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
# KAN-3은 예시. 실제 Jira 작업 번호로 교체한다.
git commit -m "feat: 기업 검색 API 구현" -m "관련 작업: KAN-3" -m "기능: IR-COMP-01"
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

## 5. Jira KAN 작업 연결 규칙

### 작업 시작 전

Jira에서 실제 작업을 만들고 작업명·담당자·완료 조건·예정일을 적는다. 작업 번호는 Jira가 부여한 대문자 키(예: KAN-3)를 그대로 사용한다. 예시 번호를 모든 작업에 복사하지 않는다. IR-AUTH-01 같은 서비스 기능 ID와 KAN-3 같은 Jira 작업 키는 다른 값이다.

카드를 진행 중으로 옮기고 최신 develop에서 기능 브랜치를 만든다. 기존 브랜치 이름은 유지하며, 새 브랜치에 Jira 번호를 넣고 싶다면 feature/KAN-3-auth-jwt처럼 사용할 수 있다. 이 경우 접두어·설명은 소문자, Jira 키만 대문자로 쓴다. 브랜치 이름만으로 현재 Jira issues 연동이 된다고 가정하지 않는다.

### 커밋과 MR

커밋 제목에는 type과 한국어 설명을 적고 본문에 관련 작업을 기록한다.

```text
feat: JWT 회원가입 및 로그인 구현

관련 작업: KAN-3
기능: IR-AUTH-01

변경: login_id 인증과 토큰 갱신·로그아웃을 구현한다.
검증: 실제 실행한 테스트와 결과를 적는다.
남은 작업: 실제로 남은 제한을 적는다.
```

MR 제목은 `[KAN-3] JWT 회원가입 및 로그인 구현`처럼 작성한다. MR 설명에도 `관련 작업: KAN-3`와 변경·검증·제한을 적는다. 대상은 develop이다. 여러 작업과 관련되면 실제 관련된 키만 각각 기록한다. 이미 push한 커밋을 Jira 번호 추가 목적으로 amend/force push하지 않는다. 기존 MR 설명에 키를 추가한 후 연동 결과를 확인한다.

### GitLab 연동 설정

- Commit·Merge request: 체크.
- Enable comments: 체크, Standard 사용. All details는 전체 커밋 본문까지 전달하므로 필요할 때만 검토한다.
- Jira issue regex/prefix: 기본적으로 비움.
- Enable Jira transitions: 초기에는 해제. 먼저 링크·댓글이 연결되는지 확인한다.
- API 토큰은 GitLab의 해당 비밀 입력란에만 저장하고 코드·문서·채팅·캡처에 기록하지 않는다.

설정 저장·연결 테스트 후 실제 이슈 키를 포함한 관련 커밋 push 또는 MR 생성/변경으로 Jira 카드의 링크·활동을 확인한다. 이 문서 작성 시 실제 연동 성공까지 검증한 것은 아니다.

### 자동화되는 것과 직접 관리할 것

| 항목 | 관리 방식 |
|---|---|
| 작업 생성·담당자·시작/마감일·완료 조건 | 팀이 직접 입력 |
| 관련 커밋·MR 링크와 댓글 | 연동이 정상이고 실제 이슈 키를 언급했을 때 연결 |
| 진행 중·검토 중·완료 카드 이동 | 초기에는 직접 이동, 자동화는 별도 설정·검증 |
| 제출용 Excel 일정 | Jira와 자동 동기화되지 않음. 제출 전 별도 반영 |

권장 흐름은 할 일 → 진행 중 → 검토 중 → 완료다. MR을 열면 검토 중, 테스트·리뷰 후 develop에 merge하면 완료로 직접 옮긴다. 업무 진행 기준은 Jira로 통일하고 같은 상태를 Excel에도 매번 중복 입력하지 않는다.

KAN-3만 언급하면 관련 작업 연결이다. `Closes KAN-3`·`Fixes KAN-3`·`Resolves KAN-3`은 완료 전환 요청이므로 의도하지 않았다면 쓰지 않는다. GitLab의 기본 브랜치 대상 조건과 Jira 워크플로 전환 권한이 있어 develop MR에서 자동 완료된다고 가정하지 않는다. 커스텀 transition ID는 실제 워크플로에서 확인한 값만 사용한다. 11,21,31 등을 임의로 넣지 않는다.

참고: [GitLab Jira 설정](https://docs.gitlab.com/integration/jira/configure/), [이슈 연결·완료 전환 조건](https://docs.gitlab.com/integration/jira/issues/).

GitLab에서 대상 브랜치를 확인해 MR을 만들고 상대가 입력/응답·권한·실제 검증·migration/문서 누락을 리뷰한다. `.env`, 키, DB 파일, raw/processed, venv, node_modules를 올리지 않는다. 모델 변경이면 migration을 빼놓지 않는다. 파일 삭제·문서 정리도 diff에 이유를 쓴다.
