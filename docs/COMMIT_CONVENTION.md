# 커밋 컨벤션과 MR 규칙

[팀 개발 안내로 돌아가기](../START_HERE.md)

형식은 **`type: [기능 ID] 한 일`**, 기능 ID가 없는 환경/문서는 생략 가능하다. 한 기능의 API·화면·테스트·계약을 리뷰 가능한 크기로 묶는다. 줄 하나마다 또는 관계없는 기능을 전부 한 번에 커밋하지 않는다.

| type | 언제 사용 | 예 |
|---|---|---|
| feat | 새 기능 | `feat: [IR-COMP-01] 기업 검색 API와 목록 연결` |
| fix | 잘못된 동작 수정 | `fix: [IR-COMM-01] 타인 게시글 수정 차단` |
| docs | 문서·설계 설명 | `docs: 기업 응답의 공시 기준일 설명 보완` |
| refactor | 동작을 유지한 코드 정리 | `refactor: 추천 근거 조회 함수 분리` |
| test | 테스트 추가/수정 | `test: [IR-RAG-01] 범위 밖 인용 차단 확인` |
| chore | 의존성·설정·개발 도구 | `chore: Vue Router 버전 고정` |
| style | 공백·포맷만 | `style: 회사 조회 코드 들여쓰기 정리` |

브랜치 예: `feature/company-search`, `feature/auth-session`, `fix/post-permission`, `docs/team-guide`. master/main·develop 직접 push 금지, 기능 브랜치 → **합의한 통합 브랜치 MR**로 반영한다. 현재 조회된 브랜치에는 develop이 없으므로 명령을 복사해 존재한다고 가정하지 않는다. 팀이 기준 커밋·통합 대상부터 정한다. 문서 공유 브랜치는 현재 `docs/official-design-14days`다.

```powershell
git status --short
git branch --show-current
git fetch origin
git branch -a
# 작업 트리가 정리됐고 기준 커밋을 확인한 뒤 새 브랜치 생성
git switch -c feature/company-search
```

이미 작업 브랜치라면 계속 사용한다. 새 작업 시에는 합의한 최신 기준 브랜치로 먼저 이동한 뒤 분기한다. 개인 변경을 덮어쓰는 reset/자동 stash/force를 사용하지 않는다.

```powershell
git diff
# 예시 파일 대신 이번에 실제 바꾼 파일만 선택. git add .를 습관적으로 쓰지 않음
git add backend/companies/views.py
git diff --cached --stat
git diff --cached
git commit -m "feat: [IR-COMP-01] 기업 검색 API 구현"
git push -u origin feature/company-search
```

GitLab에서 대상 브랜치를 확인해 MR을 만들고 상대가 입력/응답·권한·실제 검증·migration/문서 누락을 리뷰한다. `.env`, 키, DB 파일, raw/processed, venv, node_modules를 올리지 않는다. 모델 변경이면 migration을 빼놓지 않는다. 파일 삭제·문서 정리도 diff에 이유를 쓴다.
