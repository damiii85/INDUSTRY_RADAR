# 화면·라우팅·UX 설계 v2

2026-12-10. 기존 네이비/블루·카드·분석 탭·근거/질문 전환을 보존해 Vue로 옮긴다. React/Figma 원본은 수정하지 않는다. 화면은 모두 미구현이며 UI 상태와 권한도 아래 계약으로 구현한다.

## 페이지·컴포넌트·권한·API

| 화면/route | 목적·컴포넌트 | 권한 | API ID·이동 |
|---|---|---|---|
| 메인 `/` | CompanySearchForm/List/Card, Pagination | 공개 | API-06→API-07 상세 |
| 기업 `/companies/:id` | CompanyHeader, YearSelector, AnalysisStatus, SimilarCompanyList, BusinessTimeline, CandidateList, EvidenceDrawer, RagPanel | 기본 공개, 추천/RAG 회원 | API-07~15, ?year=&as_of=&tab=&case= |
| 로그인 `/login` | AuthForm·입력 오류 | 비로그인 | API-01/03/05→안전한 내부 return_to |
| 가입 `/signup` | SignupForm | 비로그인 | API-01/02→로그인 |
| 목록 `/insights` | PostList, CompanyFilter, Pagination | 공개 | API-16, ?q=&company_id=&page=→상세 |
| 글 `/insights/:id` | PostDetail, CompanyLink, CommentList/Form | 읽기 공개·댓글 회원 | API-18/21/22→기업·수정 |
| 작성 `/insights/new` | PostForm, CompanyPicker | 회원 | API-17→생성 상세 |
| 수정 `/insights/:id/edit` | 동일 PostForm | 작성자 | API-18/19→상세 |

정적 new route와 숫자 ID route를 구분한다. route guard는 사용자 안내용이며 서버 인가를 대체하지 않는다. 익명 추천/RAG는 로그인 후 선택 기업/연도로 복귀한다. 외부 return_to는 허용하지 않는다. 마이페이지·별도 AI 페이지는 기본 범위에 없다.

## 와이어프레임

[와이어프레임 SVG](../outputs/화면설계/화면 행 1.png) · [PNG](../outputs/화면설계/화면 행 1.png). 코드와 아래 구조를 함께 검토한다.

```text
메인:    로고/탐색/인증/커뮤니티
         서비스 설명 → [기업 검색] → 기업 카드 + 지원 상태 → 페이지

상세:    기업명·기본정보·분석 지원 상태
         연도·기준일                         [AI 신사업 분석]
         과거 유사 기업 | 사업 변화 | 신사업 후보
         요약·유사도·한계 → 사례 → [근거 확인] → 원문 drawer
         선택 기업·연도·사례 / RAG 질문 → 답변 → 주장별 출처

커뮤니티: 검색·기업 조건·[작성] → 목록·페이지 → 글·연결 기업·댓글
폼:      기업 선택(선택)·제목·본문·검증 오류·[저장]·취소
```

## UX 5원칙·수용 테스트

| 원칙 | 적용 | 검증 ID·수용 조건 |
|---|---|---|
| 시각적 우선순위 | 메인 검색·상세 AI 분석·결과 근거 확인을 핵심 CTA | UX-01: 주요/보조 버튼 구분, 키보드·모바일에서도 주요 행동 식별 |
| 즉각적 피드백 | 즉시 로딩·스켈레톤·중복 방지·폼 오류 | UX-02: 요청 직후 상태 변화, 가짜 % 없음, 실패 시 입력 유지, 중복 호출 없음 |
| 점진적 공개 | 요약→이유→사례→원문, RAG 문맥 유지 | UX-03: 위험·한계는 항상 보이는 요약에도 표시, 상세 접근 가능 |
| 친절한 에러 | 검색 없음/후보 부족/미수집/AI 오류/근거 없음/권한 구분 | UX-04: 이해 가능한 다음 행동, 내부 code/키/오류 원문 숨김 |
| 목적과 일치 | URL 상태·페이지·타임라인·데스크톱 비교·반응형 | UX-05: 뒤로 가기 복원·범위 변경 시 이전 결과 격리·키보드/포커스·터치 확인 |

## 화면별 상태·검증

| 화면 | 로딩 | 빈/미확보 | 오류·복구 | 테스트 |
|---|---|---|---|---|
| 검색 | 카드 skeleton | 조건과 결과 없음 | 입력 보존·수동 재시도 | AC-01, UX-01/02/04/05 |
| 상세 | 정보/탭 별도 로딩 | 원장만 있음·연도 미지원 | 없는 기업/분석 미준비 구분 | AC-02, UX-02/04/05 |
| 추천/변화 | 계산 중·탭 상태 | 적격 후보 없음/사건일 불명 | AI 설명 실패와 계산 실패 구분 | AC-03/04/05, UX-01/02/03/04 |
| 근거/RAG | 원문/답변 로딩 | 검색 근거 없음은 unknown | 실패 시 질문 유지·수동 재시도 | AC-06/10, UX-02/03/04/05 |
| 인증 | 제출 중 | 초기 입력 | 필드 오류·안전한 공통 자격 오류 | AC-07, UX-02/04/05 |
| 글/댓글 | 목록/폼 별도 | 글 없음/댓글 없음 | 본인만 변경·삭제 확인·입력 유지 | AC-08, UX-02/04/05 |

모달은 닫을 때 원래 실행 버튼으로 포커스를 복원하고 Escape·tab 이동·가시 포커스를 확인한다. 모바일 drawer는 viewport 안에서 스크롤하고 터치 대상을 충분히 확보한다. 공시/글은 텍스트 이스케이프하며 v-html 사용을 피한다.

## Vue 구조

src/views: SearchView, CompanyDetailView, LoginView, SignupView, InsightListView, InsightDetailView, InsightFormView. components는 실제 중복 사용을 기준으로 분리한다. api는 accounts/companies/benchmark/radar/community와 공통 client, stores는 auth·선택 분석 범위만 둔다. API 결과는 company/year/as_of/mode 키로 격리한다. 입력/로딩/짧은 답변은 지역 상태를 우선한다. Router/Pinia/Axios는 아직 미설치이며 기능 MR에서 버전을 확인해 추가한다.

## Use Case와 사용자 권한

공식 F1206, PDF p.9 대응. [편집 원본](design/use-case.puml), [최신 제공 다이어그램](../outputs/UseCase.png)을 함께 제공한다. 다이어그램은 시스템 경계·actor·use case의 관계이며 API 순서도가 아니다. 미구현 설계다. 이미지에서 가입/로그인/로그아웃이 한 타원으로 묶였더라도 로그아웃은 회원 기능이다.

| 사용자 | 이용 가능 기능 | 스토리 |
|---|---|---|
| 비로그인 | 가입/로그인, 기업 검색·기본정보·공개 타임라인·출처, 커뮤니티 읽기 | US-01/02/04/06/07/08 |
| 회원 | 공개 기능+과거 추천·AI 후보·RAG·로그아웃·본인 글/댓글 CRUD | US-03/05/07/08/10 |
| 관리자 | 운영 수집·구조화·검수·공개·게시물 숨김 | US-09 |

회원은 공개 조회 actor를 상속한다. 관리자의 데이터 운영은 별도 권한이며 일반 작성자 API의 권한 우회를 뜻하지 않는다. 추천/RAG의 로그인은 선행 조건이며 로그인 화면을 매번 include하는 관계로 그리지 않는다. 회원은 관심 기업/좋아요/저장/대화 이력을 기본 사용 사례로 갖지 않는다.
