> 이 폴더는 과거 실제 검증·오류·자료 분석 기록이다. 아래 날짜의 사실과 미실행 범위를 보존한다. 현재 실행·협업은 [START_HERE](../../START_HERE.md), 현재 제출물은 [outputs](../../outputs/README.md)가 기준이다. 과거 경로·수량·팀원 미정 문구를 오늘의 상태로 해석하지 않는다.

> 2026-12-10 v2: 과거 자료/프로토타입 분석은 보존한다. 현재 범위·14일·A/B·8개 경로는 [통합 기획](../PROJECT_PLAN.md)이 우선한다. 원본 React·과거 ERD.png·과거 역할/15일 언급은 현재 구현/계약이 아니다.

# Figma Make 프로토타입 분석 및 Vue 전환 계획

2026-12-08, 첨부 ZIP의 실제 파일을 읽은 결과다. UI/UX와 동작을 보존할 전환 계획을 작성했으며 Vue 코드나 실제 API를 구현하지 않았다. 온라인 Figma 최신 화면이나 프로토타입 브라우저 실행 결과를 검증한 문서는 아니다.

## 1. 기준 자료와 보관 결과

서비스 범위는 README/gkw_README/ARCHITECTURE, 저장 설계는 ERD.md/ERD.dbml, HTTP 계약은 API.md/openapi.yaml, 데이터·추천·RAG 동작은 DATA_PIPELINE/RECOMMENDATION/RAG, 역할·순서는 DEVELOPMENT_PLAN을 기준으로 했다. 이전 미정 사항은 [OPENAPI_REVIEW.md](../OPENAPI_REVIEW.md)를 함께 확인했다.

원본은 [prototypes/figma-make](../../prototypes/figma-make)에 27개 파일/120,334 bytes로 보관했다. 상위 래퍼 폴더는 없었다. 모든 파일은 ZIP 내용과 바이트/해시가 같으며 파일별 기록은 [manifest](../../prototypes/figma-make.manifest.json)에 있다. 빌드 산출물·의존성 폴더·.env·중첩 .git은 ZIP에 없었다. `.figma` 설정/스크립트, CSS, favicon, lockfile 및 원본 안내 파일도 보존했다.

첨부 [ERD.png](../../outputs/ERD.png)는 2042×2813/445,498 bytes이며 원본과 완전히 같은 PNG다. 기존 설계 문서를 대체하지 않는다. 이번에 변경한 기존 관리 파일은 루트 `.gitignore`뿐이다.

## 2. 원본 기술 스택

| 항목 | 소스에서 확인한 내용 |
|---|---|
| 런타임 UI | React/React DOM, package 범위 ^19.0.0, lock 19.2.4 |
| 언어 | TSX/TypeScript, package ^5.7.0, lock 5.9.3, strict=true, target ES2022 |
| 빌드 | Vite 8.1.7, @vitejs/plugin-react 6.0.1 |
| 스타일 | Tailwind CSS 4.2.2 + @tailwindcss/vite. utility 대부분이 App.tsx에 있음 |
| 서체 | Google Fonts의 Inter/Noto Sans KR 400~800, system-ui fallback |
| 아이콘/도형 | App.tsx의 인라인 SVG 아이콘 15종과 RadarArt. 외부 아이콘 라이브러리 없음 |
| 실행 환경 | .mise.toml의 Node 22/pnpm 10.34.3. Vite lock의 Node 조건 ^20.19.0 또는 >=22.12.0 |
| 포맷 | oxfmt 0.76.0 |
| 데이터/네트워크 | 앱에 fetch/Axios/XMLHttpRequest/백엔드 호출 없음. localStorage/sessionStorage도 없음 |
| 라우터/상태 라이브러리 | 없음. 하나의 App과 지역 React 상태로 구성 |
| 별도 컴포넌트/이미지 패키지 | 없음. public/favicon.png만 실제 이미지 자산. 히어로는 SVG 코드 |

근거: [package.json](../../prototypes/figma-make/package.json), [pnpm-lock.yaml](../../prototypes/figma-make/pnpm-lock.yaml), [tsconfig.json](../../prototypes/figma-make/tsconfig.json), [.mise.toml](../../prototypes/figma-make/.mise.toml).

[vite.config.ts](../../prototypes/figma-make/vite.config.ts)는 React/Tailwind 외에 Make 메타데이터, 공개 디렉터리 동기화, 오류 overlay/HMR/모듈 재시도/스토리 탐색 등의 전용 플러그인을 포함한다. base는 FIGMA_PUBLIC_URL에 따라 달라지고 dev 기본 PORT=8443/strictPort=true다. Django API 프록시는 없다. 이 설정을 기존 Vue Vite 설정으로 복사하지 않는다. `.figma/make/deploy*`의 Figma CLI 배포도 실제 서비스 배포 계획으로 전용하지 않는다.

## 3. 컴포넌트 구조와 화면 구성

[src/App.tsx](../../prototypes/figma-make/src/App.tsx)는 280줄/36,247 bytes로 화면·목업·상태가 한 파일에 들어 있다. `main.tsx`는 StrictMode로 App을 마운트하고 CSS를 가져온다. 컴포넌트는 다음 여섯 개다.

| 컴포넌트 | 위치(App.tsx) | 역할 |
|---|---|---|
| Icon | 3~24줄 | 15종 SVG path 선택, 크기/현재색 제어, aria-hidden |
| RadarArt | 47~74줄 | 그리드/원/그라디언트/점/빔의 정적 레이더 일러스트 |
| Dialog | 76~83줄 | native dialog, showModal(), Escape cancel, 닫기 버튼, viewport 내부 스크롤 |
| Auth | 85~106줄 | 로그인/가입 폼의 지역 입력 검증과 완료 상태 |
| Notice | 114~116줄 | 빈 데이터/로딩 안내용 텍스트 카드 |
| App | 118~280줄 | 랜딩/기업 상세 전환, 네 개 탭, 근거/AI 모달, 모든 목업 상태 |

App의 상태는 draft/query/industry/company/year/tab/peer/auth/source/ai/question/answer/aiStatus의 13개다. timer와 상세 main 포커스용 target은 ref다. Dialog에도 별도 DOM ref가 있다.

| 화면/영역 | 구성과 역할 | 소스 근거 |
|---|---|---|
| 공통 헤더 | 로고, 기업 검색/이용 방법 스크롤, 로그인/가입 버튼. 로그인 후 사용자 메뉴는 없음 | 189~198줄 |
| 홈 히어로 | 네이비 배경/레이더, 검색 폼, 추천 검색어 3개 | 199~213줄 |
| 기업 탐색 | 산업 select, 결과 수/검색 지우기, 회사 카드 4개, 빈 결과/필터 초기화 | 214~225줄 |
| 이용 방법 | 검색→비교→후보의 3단계 카드 | 226줄 |
| 기업 상세 상단 | breadcrumb, 기업명·영문명·분류·종목코드, 사업연도 select, 주요 사업/제품 | 227~236줄 |
| 현재·과거 유사 기업 | 탭 설명, 다른 기업 3개의 비교 카드, 예시 점수/공통 특징/상세, 과거 카드의 사업 변화 이동 | 238~250줄 |
| 사업 변화 | 비교 사례 기업 select, 사건일/보고서 연도를 구분한 3단계 수직 타임라인, 근거 및 후보 이동 | 251~256줄 |
| 신사업 검토 후보 | 분야 제목/공급 배지, 사례·추천 근거·연관성·위험·관련 보고서 5항목, 근거/질문 버튼 | 257~263줄 |
| 근거 모달 | 기업·보고서 연도·절·가상 인용, DART 검색 링크, 이 근거에 질문 | 272줄 |
| RAG 모달 | 선택 범위 설명, 추천 질문 3개, textarea, 로딩/오류/단일 답변/가상 인용 | 273~278줄 |
| 공통 푸터 | 프로토타입/실제 공시·AI 미연동 표시 | 270줄 |

홈/기업 상세는 별도 URL 없이 company 상태의 null 여부로 전환된다. 회원가입/로그인·근거·RAG는 overlay 대화상자이며 별도 상세 drawer는 없다. 브라우저 새로고침/직접 링크/뒤로 가기 복원은 구현되어 있지 않다.

## 4. 디자인 요소와 재사용 범위

| 요소 | 실제 사용 | 전환 시 활용 |
|---|---|---|
| 기본 팔레트 | 페이지 #f5f7fa, 본문 #101c31, 히어로 #0b1b35, 강조 #83baff, blue-700/800, slate 계열 | 같은 의미의 CSS 변수와 컴포넌트 스타일로 옮김. 새로운 색상 체계 확장 불필요 |
| 프레임 | max-w-[1440px], px-5/sm:px-10/lg:px-[72px] | 최대 폭·기기별 좌우 여백 유지 |
| 버튼·필드 | primary/secondary/field 상수, min-h-11, rounded-lg, 아이콘 gap, focus-visible | 형태/최소 터치 영역·포커스 표시 유지. 실제 disabled/loading 추가 |
| 카드/모달 | rounded-xl/2xl, 옅은 border/shadow, 흰 바탕. dialog max-w-xl, max-height 100dvh-2rem | 같은 밀도·스크롤 경계·배경 overlay 유지 |
| 타이포그래피 | Inter/Noto Sans KR, 작은 라벨/강한 제목, hero clamp(2.05rem,4vw,3.625rem), break-keep | 선언 재사용 가능. 실제 폰트 로딩/모바일 줄바꿈은 추후 브라우저 확인 |
| 간격 | gap-2/3/4/5, p-4/5/6/7, section py-11/12 등 utility 조합 | JSX의 className에서 스타일을 추출해야 함. index.css만 복사하면 재현되지 않음 |
| 아이콘 | 24×24, stroke=currentColor, strokeWidth=1.65 | SVG path/좌표는 재사용. JSX camelCase 속성·fragment/map을 Vue SVG template으로 변환 |
| 레이더 | 630×440 viewBox, pattern/mask/gradient/점 좌표 | Vue 템플릿 또는 정적 SVG로 재사용. 여러 인스턴스의 ID(grid/beam 등) 충돌 방지 |
| favicon | public/favicon.png | 원본 자산 보존. 실제 서비스 브랜드 적용은 팀 검토 |

React Router·아이콘·차트·motion 라이브러리를 도입하지 않고도 현재 동작을 재현할 수 있다. Tailwind는 원본의 실행 의존성이지만 현재 Vue 서비스의 확정 의존성이 아니다. 기본 계획은 기존 Vue CSS로 팔레트·레이아웃을 옮기는 것이며, Tailwind 도입이 필요하다면 이유/범위를 설명하고 별도 승인을 받는다. Google Fonts는 외부 요청을 사용하며 font binary는 ZIP에 없다.

## 5. 인터랙션 분석과 보존할 동작

| 조작 | 원본의 실제 처리 | Vue 전환 시 보존/조정 |
|---|---|---|
| 검색 입력/제출 | draft와 확정 query 분리. submit에서 trim 후 기업 영역으로 이동 | ref/computed, @submit.prevent. Enter 제출·명시적 검색을 유지하며 DEVELOPMENT_PLAN의 debounce/취소 정책과 적용 시점 합의 |
| 검색어 매칭 | 이름/영문명/6자리 종목코드, 소문자·공백 제거 substring | 실제 q 계약은 이름/종목코드 부분 일치·corp_code 정확 일치. 영어/공백 정규화는 API 지원을 추측하지 않음 |
| 산업 필터 | 4개 목업 industry label과 정확 일치 | 현재 API에 산업 파라미터 없음. 전체 결과인 것처럼 페이지 일부를 필터링하지 않음 |
| 추천 검색/초기화 | 추천어 클릭은 산업 필터까지 비움. 검색 지우기는 query/draft만 비움. 전체 초기화는 산업도 비움 | 각 버튼의 초기화 범위를 그대로 구분 |
| 기업 상세 | 선택 기업 변경, 최신 예시 연도/첫 탭/peer 초기화, 맨 위 이동 및 main 포커스 | Vue Router 이동 후 nextTick으로 포커스. 데이터 범위와 응답 캐시 키 초기화 |
| 연도 변경 | year 변경/peer 초기화, 탭은 유지 | tab 유지 가능. 서버 available_years 및 보고서 버전 선택으로 교체 |
| 탭 클릭/키보드 | aria-selected/tabpanel 연결, roving tabindex, 좌/우/Home/End. 일부 이동 버튼은 scroll+focus | Vue ref/computed 및 @keydown으로 같은 키보드 동작 보존. keydown 탐색과 실제 데이터 요청 타이밍도 검토 |
| 과거 카드→사업 변화 | peer 선택 후 타임라인 탭으로 이동 | 선택 후보의 company_id/matched_report_id와 사례 문맥을 보존. 조회 대상 기업을 명시 |
| 비교 사례 select | peer 변경. timeline/candidate 두 탭이 공유 | 승인된 실제 supporting_cases/case_id를 선택. 단순히 peer 전체를 사례로 취급하지 않음 |
| Dialog | native showModal(), Escape/닫기. backdrop 클릭 닫기 handler는 없음 | 같은 native dialog 활용 가능. focus return/중첩 dialog는 실제 브라우저 검증. 원본에 없는 backdrop 동작을 완료됐다고 보고하지 않음 |
| 근거→질문 | source 닫기 후 해당 evidence/company로 AI 열기 | 모달 전환 동작 유지. source_block_id/case_id 및 실제 근거 report 연도로 RAG scope 갱신 |
| 인증 폼 | 이름/이메일/8자 암호/확인 로컬 검사, 완료 문구. mode 전환 시 key로 상태 재생성 | 화면 모양은 재사용하지만 username 기반 실제 입력/세션/CSRF로 교체해야 함 |
| AI 질문 | trim, 빈 값은 오류. 550ms timer. 정해진 질문/정규식에만 인용 붙이고 나머지는 근거 부족. 이전 답변 한 개를 덮어씀 | 실제 1~1000자 검증→POST chat, response.unknown/citations 사용. 단일 질문/답변 UX 유지, 대화 저장 추가 없음 |
| 반복 전송/닫기 | 재전송 시 이전 timer 취소, 닫기/앱 해제 시 timer 정리. 전송 버튼 disabled 아님 | 실제 요청 중 중복 클릭 방지, 범위 변경 시 AbortController/요청 식별자로 오래된 응답 차단. 브라우저 취소가 GMS 과금 취소를 보장하지 않음 |
| 외부 링크 | DART 메인 검색 링크만 열림, target=_blank/rel=noreferrer | 실제 서버 제공 source_url로 연결. 요청에 임의 URL을 받거나 LLM이 만든 URL을 사용하지 않음 |

### 애니메이션·반응형·접근성

레이더는 정적인 SVG다. 회전 애니메이션, Framer Motion, CSS keyframes/명시적인 transition duration은 없다. hover 색/테두리/그림자, native dialog와 스크롤, 550ms 가상 로딩만 있다. requestAnimationFrame은 DOM 갱신 뒤 포커스/스크롤 호출 시점 조정에 쓰이며 지속 애니메이션이 아니다. 부드러운 스크롤을 설정한 것으로 해석하지 않는다.

CSS에는 prefers-reduced-motion, focus-visible outline이 있다. 검색 결과와 AI 응답에는 aria-live, 오류에는 role=alert, 완료에는 role=status를 사용한다. native dialog/tabpanel 및 button의 키보드 접근성을 Vue에서도 유지한다.

반응형은 utility 기반이다. 회사 카드 1열→sm 2열→xl 4열, 이용 방법은 md 3열, 유사 기업은 lg 3열, 상세 정보는 sm/md 2열, 탭은 좁은 화면에서 2×2 grid다. 큰 레이더는 lg 미만에서 숨긴다. 헤더는 wrap하며 작은 화면에서 메뉴 순서를 바꾼다. dialog는 viewport 여백/최대 높이/내부 스크롤을 갖는다. **이는 코드 규칙 확인이며 실제 모바일 viewport 렌더링·가로 overflow·대비 검사 결과는 아니다.**

### 로딩·빈 데이터·오류

검색 결과 0개와 필터 초기화, 가장 이른 목업 연도에서 과거 비교 없음/사례 없음, 인증 입력 오류/완료, AI loading/빈 질문/근거 부족 상태가 있다. 반면 검색·상세·추천·근거의 네트워크 로딩, 페이지네이션, 401/403/409/429/502/503/504, 지원하지 않는 기업, 정정 처리 중, 부분 후보 제외/표본 부족, RAG 다중 인용은 없다. 실제 데이터 전환 시 이 상태들을 Notice/LoadingState/ErrorMessage로 채워야 한다.

## 6. React → Vue 전환 계획

아래는 계획이며 실제 Vue SFC/라이브러리/서비스 코드가 생성된 상태가 아니다. 작은 기능 단위로 기존 [DEVELOPMENT_PLAN](../DEVELOPMENT_PLAN.md)의 컴포넌트 이름을 우선 사용한다.

| 원본 | Vue 대응 | 재사용/재작성 구분 |
|---|---|---|
| App 분기 | `/` CompanySearch, `/companies/:id` 분석 통합 상세 | 기존 4페이지 구조 유지. 별도 /analysis 추가 없음 |
| Auth + Dialog | `/login`, `/signup`의 AuthForm, 필요 시 공통 dialog 외형 재사용 | 원본은 모달이나 계획은 route page. route 기반 직접 접근을 유지하면서 동일 폼/복귀 흐름을 구현하는 방식 합의 |
| Icon / RadarArt | SvgIcon / RadarArt.vue(복수 사용에 필요한 수준만) | path/좌표/색은 재사용, JSX/SVG 속성·반복 렌더링은 재작성 |
| 헤더/검색/카드 | NavBar, CompanySearchForm, CompanyList, CompanyCard | 구조/스타일 참고, 실제 로딩/지원 여부/페이지네이션 반영 |
| 상세 상단 | CompanyHeader, YearSelector, AnalysisStatus | API 승인 데이터만 표시. 사업/제품의 DTO 누락은 아래 U03 합의 필요 |
| 탭/비교 카드 | 탭 컨테이너, SimilarCompanyList/Card | 키보드 UX 유지. mode와 연도를 별도 상태로 관리 |
| phases timeline | BusinessTimeline, StageBadge | 수직 선/카드 외형 재사용. 실제 사건/관찰/출처로 완전 교체 |
| 후보 카드/사례 select | CandidateList, BusinessCasePanel | supporting_cases와 novelty/caution 연결. 가상 역량/위험 문구 제거 |
| source dialog | EvidenceCard, SourceDrawer(기존 계획 명칭) | 실제 UI를 dialog로 할지 drawer로 할지 합의. 원문 fragment/이전 버전 표시 구현 |
| AI dialog | RagScopeBar, RagQuestionForm, RagAnswer | 추천 질문/단일 답변/근거 클릭 재사용. actual scope/unknown/error states로 재작성 |
| Notice | LoadingState/EmptyState/ErrorMessage | 상태 의미를 공유하되 범용 UI 프레임워크로 확대하지 않음 |

상태/이벤트 전환은 다음과 같다.

- useState의 입력/모달/답변 상태는 ref 또는 필요한 객체에 reactive를 사용한다. results/peers 등 파생값은 computed로 바꾼다. 영속 사용자/분석 범위가 필요한 부분만 계획된 Pinia auth/analysis store로 둔다.
- useRef DOM은 template ref, useEffect 초기화/정리는 onMounted/onBeforeUnmount/watch와 nextTick으로 바꾼다. dialog showModal/close 시점과 포커스 복원을 검증한다.
- onClick/onChange/onSubmit/조건부 JSX/map은 @click/v-model/@submit.prevent/v-if/v-for로 옮긴다. event.preventDefault 및 keyboard navigation을 유지한다.
- Vue Router query에 연도·mode·tab·case를 저장해 직접 접근/뒤로 가기/새로고침을 복원한다. `year < latest`로 historical mode를 정하지 않는다. route id/선택 사례 기업/RAG scope를 별도 의미로 구분한다.
- Axios client는 계획대로 baseURL=/api/, withCredentials, X-CSRFToken, timeout/공통 JSON 오류를 처리한다. `GET csrf → signup/login POST → 회전 토큰 갱신 → GET me` 및 logout 후 재초기화를 따른다. 익명 POST에도 CSRF가 필요하다.
- 요청/캐시는 company_id/reference_year/mode/as_of/case/years를 포함한 범위로 구분한다. 기업/연도/사례 변경 시 답변·인용을 비우고 늦게 도착한 이전 응답을 표시하지 않는다. 실제 API 응답 DTO와 화면용 표시 모델의 변환은 작게 유지한다.

## 7. 화면별 API 연결 계획 — 기존 15개 API

| 화면/행동 | 기존 API | 연결할 데이터/조건 |
|---|---|---|
| 앱 초기화/폼 CSRF | GET /api/accounts/csrf/ | cookie와 csrf_token. 입력 화면 모양과 독립적으로 초기화 |
| 가입 | POST /api/accounts/signup/ | username/password/password_confirm, email 선택. 자동 로그인 없음 |
| 로그인 | POST /api/accounts/login/ | username/password, user/회전 csrf_token/session cookie |
| 헤더 로그아웃 | POST /api/accounts/logout/ | body {}, 세션 종료 후 CSRF 재초기화 |
| 헤더/store 복원 | GET /api/accounts/me/ | user{id,username,email}. 익명 401 처리 |
| 회사 탐색 | GET /api/companies/ | q/supported_only/page/page_size, count/results/is_supported/analysis_status/available_years. 산업 필터는 계약에 없음 |
| 상세 헤더 | GET /api/companies/{id}/ | 원장·현재 profile. 영문명은 profile의 값이 존재할 때만 사용. 사업/제품 요약은 현재 응답에 없음 |
| 기준연도/버전 | GET /api/companies/{id}/reports/ | available_years와 실제 reports fiscal_year/rcept_no/selected/analysis_state. 로컬 latest 계산 제거 |
| 현재·과거 비교 | POST /api/benchmark/similar/ | company_id/mode/reference_year/as_of/limit. actual matched_year/report/score/reason/excluded/warnings |
| 사업 변화 | GET /api/companies/{id}/changes/ | case/event_key/stage/partial event_date/observed_at/evidence/supporting_report_ids. 조회 대상 회사 명시 |
| 사례 선택 | GET /api/companies/{id}/cases/ | 승인 사례 id/case_key/latest_stage/매출 근거/상세 URL. peers와 사례 수를 동일시하지 않음 |
| 상세 사례 | GET /api/radar/cases/{id}/ | 실제 existing/expansion/subject/observations와 하위 제품. 라우트 기업과 다르면 표시 범위 분리 |
| 신사업 후보 | POST /api/benchmark/recommendations/ | expansion_tag/title/novelty/similarity_score/supporting_cases/caution. 추가 수치/역량 추정 금지 |
| 근거 모달 | GET /api/radar/evidence/{id}/ | SourceBlock PK, text/offset/next_start/is_superseded/source_url. source_block_id가 없으면 임의 생성 금지 |
| 질문/답변 | POST /api/radar/chat/ | company_id/years 1~3개/선택 case_id/question/as_of. answer/unknown/scope/citations/retrieval/request_id |

가입/로그인 외의 계산 POST는 로그인 필수다. 공개 회사/보고서/사례/근거 조회를 로그인으로 막지 않는다. 기본 User·세션·CSRF를 그대로 유지하며 이메일 로그인용 custom User/JWT를 추가하지 않는다.

## 8. ERD·API·UI 정합성 검토

### 새로 확인된 차이

원본 파일과 기존 계약은 수정하지 않았다. 아래 권고는 합의할 방향이며 새 기능 도입 승인이 아니다.

| ID | 원인/확인 근거 | 영향 | 권장 해결 방법 |
|---|---|---|---|
| U01 인증 | App 91~100줄은 이름 필수/이메일 로그인·가입, 로그인도 8자 검사. API는 username, 가입 email 선택, 기본 User 유지 | 원본 폼을 그대로 연결할 수 없음. 이름을 username으로 묵시 변환하면 중복/표시 의미 문제 | 폼 외형/오류 UX만 보존하고 사용자명 입력으로 변경. password_confirm wire 이름 매핑. 로그인에 가입용 최소 길이 규칙을 재적용하지 않음 |
| U02 검색/산업 필터 | 목업은 영문명·공백 제거 검색/industry select. 회사 API query는 q/supported_only/page/page_size뿐이고 목록에 영문명/산업 라벨 없음 | 새 query를 보내면 unknown field 정책과 충돌. 현재 페이지 로컬 필터는 전체 검색 결과처럼 보일 수 있음 | 현재 계약으로 지원하는 검색 유지. 산업 select 지원 여부는 별도 합의 전 비활성/설명 처리 제안. 추가 API/외부 분류 데이터는 도입하지 않음 |
| U03 기업 요약 | 원본 en/business/products/feature는 목업. CompanyDetail은 profile만, CompanySnapshot.facts/feature_parts는 DB에 있으나 이를 공개하는 승인 요약 필드는 없음 | 상세의 주요 사업/제품, 카드 영문명, 기술 연관성을 실제 응답에서 그대로 채울 수 없음 | 영문명은 detail.profile 값이 있으면 사용. 승인된 연도별 요약 DTO를 어디에 노출할지 합의하거나 현재 계약에서 없는 영역은 미제공으로 표시. 현재 profile로 과거 특징을 채우지 않음 |
| U04 연도/공시 | latest를 현재 브라우저 날짜와 4월 경계로 추정, years=4/5와 yearFloor로 범위 생성. 기준일 as_of UI 없음 | 지원하지 않는 연도/정정본이 표시되고 회사별 공시 일정·과거 cutoff를 무시 | available_years 및 실제 유효 reports로 연도 선택. as_of의 값/의미를 화면에 명시하고 현재 KST 기본값은 서버 기준 사용 |
| U05 비교 점수/연도 | 원본은 배열 순서로 86/89−i×6−연도차의 % 생성, historical은 항상 year−1. API는 raw cosine [-1,1], 과거 기업별 최고 적격 연도 | 점수 의미/정렬/후보연도/부족 상태가 다름 | 카드 외형 유지, actual similarity_score와 matched_year/report_id 사용. 성공률도 임의 %도 만들지 않음. 후보 없음/4개 미만도 정상 표시 |
| U06 타임라인 기업 범위 | 기업 상세 안 timeline/candidate의 기본 대상은 query 기업이 아니라 첫 peer 또는 선택 peer | route 기업 id로 changes를 호출하면 보이는 회사와 데이터가 달라짐. peer case를 query 회사 case_id로 보내면 400 | 후보→사례 문맥을 명시적으로 보존하고 대상 기업 제목을 보여 줌. 해당 peer의 changes/cases를 호출하거나 peer 상세로 이동하는 방식을 합의. URL/RAG 범위를 혼합하지 않음 |
| U07 사건/이후 사례 | caseYear=year−1; 사건 연도는 year−3/−2/−1, 보고서 연도는 year−3/−1/−1. 예: reference 2025, matched 2024, 최종 사건/보고서 2024 | 실제 추천 규칙 observation.report.fiscal_year>candidate_year를 충족하지 않으며 이후 진입 증거가 아님 | 타임라인 외형만 재사용. 실제 승인 관찰/부분 날짜/이후 사건 판정으로 대체. 연도 산식/단조 3단계를 알고리즘으로 옮기지 않음 |
| U08 단계 | 계획/연구개발/공급 세 라벨만 있으며 평가용 초도 공급을 가정. 실제 stage는 9개이고 양산/매출은 별도 nullable bool | 연구/개발을 구분할 수 없고 평가용 공급을 production_supply로 자동 승급할 위험 | stage 상수/표시 문구를 통일. 라벨만으로 API enum 역변환하지 않고 승인 stage와 bool을 그대로 사용. withdrawn/unknown/revenue 등 표시도 준비 |
| U09 추천 근거/신규성 | 후보 분야는 query company.area, 연관성은 query.feature, 정해진 위험 문구. 실제는 expansion_tag/novelty/supporting_cases/caution | 원문에 없는 기술 전이·신규성·위험 분석을 사실처럼 보일 수 있음 | 카드의 5항목 구조는 유지할 수 있으나 승인 사례/근거로 채울 수 있는 항목만 표시. unknown/기진출 제외를 반영. 풍부한 설명 DTO가 필요하면 계약 합의부터 |
| U10 출처 | Evidence는 company/year/section/quote/status뿐. 공시 접수번호/source_block_id/실제 source_url 없음, DART 메인으로 연결 | 실제 보고서 버전/원문 대조·정정 표시가 불가 | Citation/EvidenceFragment에 연결하고 서버 source_url 사용. 가상 문구를 실제 seed/인용으로 수입하지 않음 |
| U11 RAG 범위 | AI 설명은 query company/year를 앞에 표시하지만 evidence는 peer와 다른 보고서 연도일 수 있음. 요청 자체는 없음 | 그대로 이식하면 질문 범위가 출처와 다르고 다른 회사/연도 근거를 섞을 수 있음 | 근거/사례 선택 시 RagScopeBar를 실제 사례 company_id/요청 years로 전환하고 사용자에게 표시. case 소유 회사 일치/1~3년/as_of 검증. 클라이언트 quote/URL은 요청에 넣지 않음 |
| U12 라우팅/인증 상태 | 전부 useState 전환, 인증은 modal input 검사뿐. 로그인 성공/로그아웃 메뉴·직접 URL 없음 | 계획된 /login /signup /companies/:id와 history/return flow 미충족 | Vue Router의 기존 4개 경로 사용, 동일 폼/대화상자 외형을 재사용. Pinia auth/세션 복원/토큰 회전 반영 |
| U13 오류/부족 상태 | 원본은 목업 빈 결과·빈 질문만 처리. 계산 API 인증/정정/GMS/표본 부족 상태 없음 | 무응답/로딩 고착·오류를 근거 부족으로 오인 | 공통 상태 컴포넌트로 401/403/409/429/502/503/504, warnings/excluded, unknown 및 빈 결과를 구분. 제한 중 자동 무한 재시도 금지 |

### DB/API 필드 대응

| 화면 데이터 | DB와 API의 관계 |
|---|---|
| 목업 code | 실제 stock_code 6자리. corp_code 8자리나 Company.id와 혼용 금지 |
| 기업명/종목코드 | Company 직접 저장값. 영문명은 현재 profile에 있을 수 있으나 목록 DTO에는 없음 |
| 사업/제품/근거 태그 | 승인 Snapshot.facts/feature_parts. 기본 Company.profile 또는 목업 feature로 대체 불가 |
| selected/available_years/analysis_status | 유효 보고서/준비 상태에서 서비스 계산. 새 Company 컬럼이 자동 필요한 것은 아님 |
| 사례/관찰 | BusinessCase와 CaseObservation. 반복 보고서마다 별개 신규 사례를 생성하지 않음 |
| 사건일/관찰일/사업연도 | event_date 부분 JSON / report.filed_at / report.fiscal_year. 서로 대체하지 않음 |
| 인용 메타데이터 | evidence JSON의 source_block_id→SourceBlock→BusinessReport에서 서버 보강. JSON 내부 ID는 SQL FK가 아님 |
| 점수/novelty/주의 | 서비스 계산 결과. 추천/성공확률 저장 테이블 추가 불필요 |
| AI 답변/인용 | RAG 검색·검증 결과. 영구 대화 저장 모델 없음 |

### ERD 이미지 및 이전 미정 사항

이미지에 보이는 15개 테이블/주요 컬럼·nullable·타입은 DBML과 판독 가능한 범위에서 일치한다. User integer와 도메인 bigint, Snapshot/Chunk의 vector(1536), 부분 날짜 JSONB가 확인된다. 단, 관계선 교차/축소 때문에 모든 FK 선을 픽셀 단위로 입증한 것은 아니며 조건부 UNIQUE/복합 인덱스/삭제 정책/JSON 검증은 이미지에 충분히 드러나지 않는다. 이를 누락된 모델/새 설계 오류로 단정하지 않는다.

[OPENAPI_REVIEW](../OPENAPI_REVIEW.md)의 다음 항목은 **여전히 미해결**이다. 새로운 PNG나 프로토타입이 해결하지 않는다.

- filed_at_precision 저장 위치와 전체 값(D/E01), 문자열 길이, Case/Observation review_status 및 reviewed_by 삭제 정책.
- Company analysis_status/available_years, 사례 latest_stage/revenue_confirmed 집계 및 DTO required/null/생략 규칙.
- 타임라인과 case detail의 관찰 필드 차이, title/product_label의 표시 규칙.
- 부분 날짜 구간 정렬과 JSONB B-tree 인덱스의 의미 차이. SQL/Python 정책 합의 필요.
- 20000자 초과 evidence의 offset 생략 동작, RAG 인용 offset·정정 버전 표시 방법.
- data_pending/analysis_not_ready와 ai_unavailable/service_unavailable의 공개 코드 매핑.
- 추천 query에 선택 공시 접수번호를 포함할지 여부.

### MVP 범위 판단

현재 검색/네 탭/사례·근거·질문은 기존 MVP 범위다. 이용 방법·정적 레이더·추천 검색어는 검색 화면의 표시 요소라 새 백엔드 기능이 필요하지 않다. 재무 차트·관심 기업·다운로드·자유 입력 기업 분석·대화 저장은 이 ZIP에서 구현된 기능으로 확인되지 않았으며 기존 보류를 유지한다.

산업 필터, 영문명 검색, 승인 사업/제품/기술 설명의 새 공개 필드, 이메일 로그인은 현재 API가 그대로 지원하지 않는다. 추가 API/모델/외부 데이터로 기획을 확장하기보다 기존 계약으로 표현 가능한 범위와 보류할 표시를 먼저 합의한다. 시각 동작의 보존과 가상 데이터/검증 없는 판정의 보존은 구분한다.

## 9. 팀원별 범위와 권장 순서

기존 역할을 유지한다. A=근우, B=팀원이다. 서비스 방향이나 소유권을 새로 나누지 않았다.

| 작업 | 주 담당 | 함께 확인할 점 |
|---|---|---|
| 공통 모델/정밀도/상태·부분 날짜·출처 계약 | A(분석), B(Company/인증), 공동 승인 | DB/DTO/시각 자료 동시 합의, migration 순차 소유 |
| 기업 검색·기본정보·인증·라우트/헤더 | B | A가 입력 범위/CSRF/원장과 승인 특징 구분 리뷰 |
| 승인 데이터·사례·유사도·후보 및 해당 Vue 탭 | A | B가 실제 원문과 신규성/단계/목업 제거 확인 |
| 타임라인·근거 모달/패널 및 API | B | A가 회사/연도/정정/부분 날짜/인용 확인 |
| RAG | A 중심 pair | A 검색·검사·범위/폼, B 답변·출처·오류 연결. 원본 질문 UX를 공동 대조 |
| 디자인·접근성·반응형·두 PC 시연 | 공동 | 원본과 변경된 필수 데이터 의미/상태를 구분해서 검토 |

권장 개발 순서는 다음과 같다.

1. U01~U04/U06/U11과 기존 저장/DTO 미정 사항을 합의한다. 동일 Figma export/DBML/OpenAPI 버전을 팀 기준으로 승인한다.
2. DEVELOPMENT_PLAN의 Company/분석 모델, 세션/CSRF, 소수 승인 seed를 순서대로 구현한다. 원본 4개 회사를 실제 수집 범위로 자동 확대하지 않는다.
3. B의 검색/인증/기본정보 흐름에서 색상·버튼·그리드를 Vue로 옮기고 실제 API·빈 상태를 연결한다. 원본 React는 보관 상태로 유지한다.
4. 실제 보고서/근거 조회와 타임라인을 연결해 공시·사건 날짜·기업 범위의 기준을 검증한다.
5. 현재→과거 비교 탭, 신규성/근거 기반 후보를 순서대로 연결한다. peer→timeline 이동·키보드 탭 UX를 대조한다.
6. RAG scope/단일 질문/근거→질문 전환과 오류를 연결한다. 중복 클릭/늦은 응답/취소/다른 회사 인용 유출을 검증한다.
7. 원본을 기준으로 모바일·키보드·dialog 포커스/scroll·빈 데이터·네트워크 오류를 확인한다. 두 PC의 같은 seed에서 계약 테스트와 시연을 수행한다.

지금은 **자료 통합과 정적 분석까지 완료**한 상태다. 데이터 계약과 인증/화면 범위 차이가 남아 있으므로 서비스 구현을 바로 승인된 것으로 간주하지 않는다. 위 합의 후 기존 15일 계획에 따라 개발할 준비 자료는 갖춰졌다.

## 10. 검증·보안·GitLab 공유 결과

| 구분 | 실제 수행 결과 |
|---|---|
| ZIP 안전한 경로/무결성 | CRC 검사 통과. 절대경로/상위 탈출/역슬래시·드라이브 경로/symlink/대소문자 중복 및 제외 폴더 검사. 27개 모두 안전한 경로로 추출 |
| 원본 보존 | ZIP과 파일별 바이트/SHA-256 비교, manifest 작성. PNG 바이트/해상도/해시 일치 |
| 소스 분석 | App.tsx 280줄, 전역 CSS, main/tsconfig/package/lock/mise, Vite 및 Make 스크립트를 확인. 앱 네트워크·라우터·브라우저 저장 코드 없음 |
| 구문 검사 | 기존 frontend에 설치된 @babel/parser로 App.tsx/main.tsx/vite-env.d.ts/vite.config.ts의 TS/TSX 구문 해석 통과. 원본 앱을 실행하지 않았고 타입 검사/빌드 통과를 뜻하지 않음 |
| 민감정보 | 텍스트의 개인키 header, 대표 provider token, 하드코딩 credential 대입/인증 URL 패턴 검사에서 후보 0개. 값은 출력하지 않음. 임의 모든 종류의 비밀 부재를 증명한 것은 아님 |
| Git 속성/제외 | 원본 .gitattributes/public override 확인. favicon filter unset, ERD PNG filter unspecified. 제외 경로 22가지가 실제 ignore되고 공유할 32개 파일은 ignore되지 않는지 확인. 원격/LFS 설정 변경 없음 |
| 기존 파일/문서 연결 | 기준 문서 및 backend/frontend의 기존 파일 51개 해시 유지. 새 문서 상대 링크/공백 검사 통과 |
| 미수행 | pnpm 설치·의존성 다운로드·tsc·build·dev 서버·브라우저/반응형/실제 이벤트 실행·실제 API/GMS/DB 검증·온라인 Figma 최신 버전 비교 |

이번 소스/PNG는 합계 565,832 bytes(약 553 KiB)이며 최대 단일 신규 파일은 ERD PNG 약 435 KiB다. 문서/manifest 포함 신규 파일은 32개, 총 약 603 KiB다. 대용량 ZIP/node_modules를 저장할 필요가 없다. 원본 해시·ignore·링크 및 기존 파일 보존 검사를 수행했다.

GitLab 공유 대상은 `.gitignore` 보완, docs/design의 3개 파일, prototypes/README.md, manifest, 원본 27개 파일이다. 기존 미커밋 ERD.dbml/openapi.yaml/OPENAPI_REVIEW.md는 이전 작업 산출물로 별도 구분한다. node_modules/dist/build/.env/키 파일/캐시/임시/중첩 .git은 제외한다.

권장 커밋 메시지는 `docs: Figma Make 원본과 ERD 이미지 통합 및 Vue 전환 계획 정리`다. stage·commit·push·브랜치 생성은 하지 않았다. 사용자/팀 합의가 필요한 설계 결정을 원본 수정으로 대신하지 않았다.
