# 둘이 작업할 때 Git 사용법

[커밋·MR 규칙](COMMIT_CONVENTION.md) · [팀 개발 안내](../START_HERE.md)

명령은 저장소 루트 PowerShell 기준이다. 아래 commit/push 예시는 팀원이 직접 실행할 절차다. Codex의 commit/push는 별도 명시적 요청이 필요하다. master/main/develop에 직접 push하지 않는다.

## 1. 작업 시작과 브랜치 만들기

```powershell
git status
git branch --show-current
git fetch origin
git branch -a
```

status는 저장하지 않은 Git 변경과 충돌 여부, branch는 현재 작업 위치를 확인한다. fetch는 원격 추적 정보만 갱신하며 작업 파일을 합치지 않는다. 먼저 팀이 통합 브랜치를 정한다. 아래는 master를 통합 기준으로 합의했을 때의 예시다. develop을 쓰기로 했다면 해당 이름으로 바꾼다.

작업 트리가 깨끗하고 새 기능을 시작할 때:

```powershell
git switch master
git pull --ff-only origin master
git switch -c feature/company-search
```

pull의 --ff-only는 갈라진 이력을 임의로 병합하지 않고 중단한다. switch -c는 최신 기준에서 새 브랜치를 만든다. 이미 작업 중인 기능 브랜치는 그대로 사용한다. 변경이 남아 있으면 먼저 아래 보관 방법을 선택하며 강제로 브랜치를 전환하지 않는다.

## 2. 변경을 보관하는 두 방법

완결된 작업은 파일을 골라 커밋한다. 사용자 작업이 섞여 있으면 전체를 한 번에 넣지 않는다.

```powershell
git diff
git add backend/companies/views.py
git diff --cached
git commit -m "feat: [IR-COMP-01] 기업 목록 조회 구현"
```

add는 다음 커밋에 넣을 변경을 선택하고 cached diff는 실제 커밋될 내용을 보여준다. 삭제 파일과 비밀키도 확인한다.

아직 커밋할 단계가 아니라면 본인이 보관 범위를 확인한 뒤 stash를 사용할 수 있다.

```powershell
git stash push -u -m "before integrating origin master"
git stash list
git status
```

-u는 untracked 파일도 보관한다. ignored인 .env·DB·원문은 포함하지 않으므로 stash를 데이터 백업으로 생각하지 않는다. 완료 후 원래 작업 브랜치에서 정확한 항목을 확인하고 복원한다.

```powershell
git stash apply 'stash@{0}'
git status
```

apply는 보관본을 남겨 두므로 복원 충돌 시 다시 확인할 수 있다. 복원·파일 검토·검증이 끝난 후에만 해당 stash를 drop한다. 자동 stash나 전체 삭제로 문제를 숨기지 않는다.

## 3. push 직전에 최신 변경 반영

로컬 변경을 커밋해 작업 트리를 정리한 뒤 기능 브랜치에서 실행한다. 먼저 같은 원격 기능 브랜치를 여러 명이 사용했는지 확인한다.

```powershell
git fetch origin
git status -sb
# 같은 이름의 원격 기능 브랜치가 있을 때만 실행
git pull --no-rebase origin feature/company-search
# 팀 통합 기준이 master인 경우
git merge origin/master
```

첫 pull은 같은 기능 브랜치의 동료 커밋을 반영한다. merge origin/master는 다른 기능에서 통합된 변경을 현재 기능 브랜치에 반영한다. 대상이 다르므로 기능 브랜치에서 무조건 pull origin master만 반복하지 않는다. 충돌을 해결하고 관련 테스트·실행 확인을 마친 뒤:

```powershell
git diff --check
git status
git push -u origin feature/company-search
```

GitLab MR의 대상 통합 브랜치를 확인하고 상대가 리뷰한다. push 직전에도 원격은 바뀔 수 있으므로 거부되면 다시 fetch·병합·검증한다. --force로 덮어쓰지 않는다.

## 4. 충돌 메시지별 해결

| 메시지 | 원인 | 해결 |
|---|---|---|
| local changes would be overwritten | 커밋하지 않은 파일과 원격 수정/삭제가 겹침 | pull은 중단된 상태다. diff로 작업을 확인해 커밋 또는 stash 후 다시 반영한다. |
| CONFLICT (content) | 같은 부분을 양쪽이 수정 | 아래 표식의 양쪽 의도를 읽고 최종 내용으로 편집한다. |
| modify/delete | 한쪽 삭제, 다른 쪽 수정 | 통합 위치와 제출 필요성을 확인한다. 유지하면 편집 후 add, 삭제가 합의됐다면 정확한 파일만 rm한다. |
| add/add | 같은 경로를 각자 생성 | 필요한 내용을 하나로 합친다. 파일 전체를 무조건 한쪽 것으로 바꾸지 않는다. |
| non-fast-forward push rejected | 원격에 내가 없는 커밋이 있음 | fetch 후 같은 원격 기능 브랜치를 merge하고 검증한 다음 재시도한다. |
| ff-only 중단 | 로컬/원격 커밋이 갈라짐 | log --graph로 차이를 확인한다. 기능 브랜치에서 merge로 반영하며 공유 이력을 임의 rebase하지 않는다. |

텍스트 충돌 예시:

```text
시작 표식: <<<<<<< HEAD
현재 브랜치 내용
구분 표식: =======
합치려는 브랜치 내용
종료 표식: >>>>>>> origin/master
```

HEAD는 현재 브랜치, 아래쪽은 들어오는 변경이다. 둘 중 하나를 기계적으로 고르는 대신 호출 코드·API 계약까지 읽고 필요한 최종 코드만 남긴다. 표식 세 줄은 제거한다.

```powershell
git status
git diff --name-only --diff-filter=U
# 편집 후 해결한 실제 파일 경로를 지정
git add backend/companies/views.py
git diff --cached
git diff --check
# 관련 검증을 실행한 뒤 merge 완료
git commit
```

해결되지 않은 파일이 없는지 확인한다. VS Code의 Accept Current/Incoming은 방향만 선택하는 기능이며 정확성을 보장하지 않는다. stash apply 충돌은 merge commit 진행과 다르므로 status에 표시되는 상태를 먼저 읽는다.

병합을 취소하려면 병합 진행 중에 `git merge --abort`를 사용한다. pull이 시작 전에 중단됐으면 abort할 병합이 없다. stash apply에는 merge --abort를 사용하지 않는다. 이 경우 보관본을 유지한 채 파일별로 해결하고, reset --hard나 clean으로 되돌리지 않는다.

## 5. Excel·Word·migration 충돌

Excel/Word는 텍스트처럼 줄별 병합할 수 없다. 양쪽 버전을 별도 검토 위치에 확보하고 앱에서 비교한 뒤 필요한 셀·문단을 반영한다. 삭제/이동이라면 최신 문서의 목적지와 내용을 먼저 확인한다. ours/theirs 일괄 선택은 상대 변경을 잃을 수 있다.

migration은 Git 표식을 없애도 Django 의존성 충돌이 남을 수 있다. 모델 담당자와 변경 의도·적용 이력을 확인하고 START_HERE의 migration 절차를 따른다. makemigrations --merge는 독립 변경의 분기 정리에만 검토하며, 같은 필드의 의미 충돌을 자동 해결하지 않는다. 기존 파일 삭제·번호 변경·--fake·DB/volume 삭제로 맞추지 않는다.

## 6. 이번 저장소에서 실제 발생한 상황

2026-12-11 현재 브랜치는 docs/official-design-14days다. fetch로 origin/master가 67f727f까지 갱신됐다. pull --ff-only는 outputs/README.md와 outputs/구미1반_3조_간트차트.xlsx의 미커밋 변경 때문에 시작 전에 중단됐다. 원격은 해당 제출 파일들을 삭제하는 변경을 포함하므로 먼저 제출 자료의 유지 위치를 결정해야 한다.

현재 다수 수정·삭제·신규 파일이 섞여 있다. 소유자가 기존 변경을 검토해 보관한 후 pull을 다시 시도하고, 제출물 삭제가 여전히 타당한지 검토한다. 이번 작업에서는 자동 stash·commit·push·파일 삭제를 실행하지 않았다.

충돌 기록에는 발생 브랜치/커밋, 원인, 최종 선택과 이유, 확인한 테스트를 남긴다. 프로젝트 종료 시 실제 브랜치 목적과 커밋 캡처를 README에 정리하고 초기에 합의한 규칙 준수 여부를 회고한다.

### 후속 처리: pull 완료

사용자 요청에 따라 기존 수정·신규 파일을 stash -u로 보관한 뒤 pull --ff-only origin master를 다시 실행해 67f727f까지 반영했다. stash apply 시 위 두 파일에서 modify/delete 충돌이 발생했다. 미완성 로컬 작업 유실을 막기 위해 두 파일은 로컬 내용으로 보존하고 충돌을 해소했다. 이후 스테이징을 해제해 검토 전 작업 상태로 두었다. 원격 삭제 의도를 최종 제출 구성에 어떻게 반영할지는 별도 검토가 필요하다. stash 백업은 삭제하지 않았다. commit/push와 서비스 테스트는 실행하지 않았다.
