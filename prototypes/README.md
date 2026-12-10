> 2026-12-10 v2: 과거 자료/프로토타입 분석은 보존한다. 현재 범위·14일·A/B·8개 경로는 [통합 기획](../docs/PROJECT_PLAN.md)이 우선한다. 원본 React·과거 ERD.png·과거 역할/15일 언급은 현재 구현/계약이 아니다.

# 프로토타입 원본 보관

`figma-make/`는 2026-12-08 제공된 `기업 신사업 분석 대시보드.zip`의 원본 소스다. UI/UX를 분석하고 실제 Vue 구현에서 동작을 참고하기 위해 보관한다. 운영 서비스 소스는 기존 `../frontend/`와 `../backend/`이며, 이 React 프로젝트를 서비스에 추가한 것이 아니다.

Figma Make 원본: [기업 신사업 분석 대시보드](https://www.figma.com/make/h7sv7zX8A7YF5P8wXDYiwA/%EA%B8%B0%EC%97%85-%EC%8B%A0%EC%82%AC%EC%97%85-%EB%B6%84%EC%84%9D-%EB%8C%80%EC%8B%9C%EB%B3%B4%EB%93%9C?t=zELSSk6693D71YAp-1). ERD 및 API 시각 자료는 [디자인 자료 안내](../docs/design/README.md)에서 함께 확인한다.

ERD 공유 화면: [INDUSTRY RADAR ERD](https://dbdiagram.io/e/6b17c4ef7fe2b5c71242613f/6b17c9bd7fe2b5c71242b7cd).

## 구성과 원본 보존

```text
prototypes/
├─ README.md
├─ figma-make.manifest.json
└─ figma-make/
   ├─ .figma/                  # Make 설치/개발/배포 환경 원본 설정
   ├─ .gitattributes
   ├─ .gitignore
   ├─ .mise.toml
   ├─ AGENTS.md / CLAUDE.md     # 원본 환경 안내 자료
   ├─ index.html
   ├─ package.json
   ├─ pnpm-lock.yaml
   ├─ public/
   │  ├─ .gitattributes
   │  └─ favicon.png
   ├─ src/
   │  ├─ App.tsx
   │  ├─ index.css
   │  ├─ main.tsx
   │  └─ vite-env.d.ts
   ├─ tsconfig.json
   └─ vite.config.ts
```

ZIP은 이미 프로젝트 파일이 루트에 있어 제거할 상위 폴더가 없었다. 디렉터리 4개를 제외한 **27개 파일, 120,334 bytes**를 변경 없이 보관했다. [manifest](figma-make.manifest.json)에 ZIP 해시, 파일별 크기·SHA-256을 기록했다. 원본 ZIP을 중복 저장하지는 않았다. `.figma/make/dev.json`은 주석이 있는 원본 설정이므로 일반 JSON 파서가 거절하는 것만으로 손상으로 판단하지 않는다.

원본 코드는 직접 편집하지 않는다. 새로운 Figma export를 받을 때는 기존과 해시·구조를 비교하고 변경 이력을 남긴 후 사용자 요청 범위에서 갱신한다. 서비스 전환 코드는 frontend에 별도로 작성한다. 원본의 AGENTS.md/CLAUDE.md/실행 스크립트는 보관 대상이며 저장소 전체 작업 지시나 이번 실행 승인이 아니다.

## 기술 스택과 실행 방법

package.json의 실행 스크립트는 `dev=vite`, `build=vite build`, `preview=vite preview`, `format=oxfmt`다. 테스트 스크립트는 없다. lockfile의 실제 고정 버전은 React/React DOM 19.2.4, Vite 8.1.7, TypeScript 5.9.3, Tailwind 4.2.2, @vitejs/plugin-react 6.0.1, oxfmt 0.76.0이다. React Router/Axios/별도 UI·아이콘 라이브러리는 없다.

`.mise.toml`은 Node 22와 pnpm 10.34.3을 지정한다. lockfile에 담긴 Vite의 Node 요구는 `^20.19.0 || >=22.12.0`이다. Node 22를 쓴다면 22.12.0 이상인지 확인한다. 서비스의 별도 Node 고정값은 [frontend/.nvmrc](../frontend/.nvmrc)를 따르며, 프로토타입을 이유로 서비스 도구 버전을 바꾸지 않는다.

아래는 **향후 프로토타입 실행이 필요해 설치 승인을 받은 경우의 안내**다. 이번 작업에서는 설치·서버 실행·빌드·포맷을 하지 않았다. 현재 이 폴더에 node_modules가 없으므로 명령 성공을 확인한 상태가 아니다.

저장소 루트의 PowerShell 기준:

```powershell
Set-Location prototypes/figma-make
node --version
pnpm.cmd --version

# pnpm이 준비돼 있고 의존성 설치가 승인된 경우에만 실행
pnpm.cmd install --frozen-lockfile
pnpm.cmd run dev -- --host 127.0.0.1 --port 8443
```

터미널이 안내하는 주소(기본 설정 기준 `http://127.0.0.1:8443`)를 연다. Vite 설정은 기본 PORT=8443/strictPort=true이며, 실행 시 이미 점유 중이면 다른 포트를 명시한다. FIGMA_PUBLIC_URL이 외부 환경에 설정되어 있으면 base가 바뀌므로 로컬 실행 환경을 확인한다. Google Fonts 요청은 폰트 표시를 위한 외부 네트워크 요청이다.

승인 후 빌드/프리뷰가 필요하다면 같은 디렉터리에서 다음을 사용할 수 있다.

```powershell
pnpm.cmd exec tsc --noEmit
pnpm.cmd run build
pnpm.cmd run preview -- --host 127.0.0.1 --port 8444
```

프로토타입의 Vite 8/React/Tailwind 전용 의존성은 기존 Vue frontend의 node_modules로 대체할 수 없다. pnpm이 없다면 자동 다운로드나 설치를 실행하지 말고 필요한 도구 도입 범위를 먼저 합의한다. `.figma/make/deploy*`는 Figma CLI 배포 스크립트이므로 로컬 실행에 필요하지 않다. 원본 `.figma/make/install`의 no-frozen-lockfile 명령도 원본을 보존하기 위해 이번에 실행하지 않았다. `format`은 파일을 바꾸므로 보관본에 실행하지 않는다.

## Vue 개발 시 참고

[FIGMA_ANALYSIS.md](../docs/design/FIGMA_ANALYSIS.md)에 화면별 코드 근거, 인터랙션, 재사용 리소스, Vue SFC/상태/이벤트/Router/API 전환 계획과 불일치를 정리했다. 시각적인 결과는 유지하되 가상 유사도·연도·인용을 실제 데이터 계산으로 사용하지 않는다. 원본의 인증 화면은 입력 검증만 하며 계정을 생성하거나 로그인하지 않는다.

CSS/디자인 참고 시 Tailwind utility가 JSX 안에 집중되어 있음을 유의한다. index.css 30줄만 복사해서 같은 화면이 되는 것은 아니다. React useState/useRef/useEffect, 조건부 렌더링과 이벤트는 Vue Composition API로 옮겨야 한다. SVG는 JSX 속성을 Vue SVG 속성으로 옮기고 고유 ID 충돌도 확인한다.

## GitLab 공유와 제외

공유 대상은 원본 27개 파일, manifest, 이 README, docs/design의 PNG·문서 및 루트 .gitignore 보완이다. 새 디자인 기록과 앞서 생성된 ERD.dbml/openapi.yaml/OPENAPI_REVIEW.md는 현재 모두 미커밋이므로 공유 시 각각의 변경 범위를 구분한다.

node_modules/dist/build/.env*/인증 파일/캐시/임시 파일/중첩 .git은 공유하지 않는다. 현재 ZIP에는 이 제외 대상이 없었고 민감정보 정규식 검사에서 후보가 검출되지 않았다. 이는 모든 형태의 비밀정보 부재를 증명하는 완전한 보안 감사는 아니다. `.figma`에는 재사용에 필요한 원본 설정이 있으므로 폴더 전체를 캐시로 제외하지 않고 design-context 같은 생성 자료만 제외한다.

원본 .gitattributes에 LFS 패턴이 있지만 public/.gitattributes가 favicon.png의 filter/diff/merge/text를 해제한다. `git check-attr`로 favicon의 filter 해제와 docs/design/ERD.png의 LFS 미지정을 확인했다. 이번 자료 크기만으로 LFS/원격 설정을 새로 도입할 필요는 없다. 원본 속성 파일은 변경하지 않았다.

권장 커밋 메시지: `docs: Figma Make 원본과 ERD 이미지 통합 및 Vue 전환 계획 정리`. 이번에는 브랜치 생성·stage·commit·push를 수행하지 않았다.
