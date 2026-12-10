> 2026-12-10 v2: 과거 자료/프로토타입 분석은 보존한다. 현재 범위·14일·A/B·8개 경로는 [통합 기획](../PROJECT_PLAN.md)이 우선한다. 원본 React·과거 ERD.png·과거 역할/15일 언급은 현재 구현/계약이 아니다.

현재 설계: [ERD v2](ERD-v2.svg) · [ERD PNG](ERD-v2.png) · [Use Case](use-case.svg) · [UML 원본](use-case.puml) · [와이어프레임](wireframes-v2.svg). 저장 필드·제약은 ERD.md/ERD.dbml, 권한·페이지는 USE_CASE/UI_UX가 기준이다.

# INDUSTRY RADAR 디자인·설계 자료

2026-12-08 첨부 자료 정리. 기업 검색 → 현재·과거 유사 기업 → 사업 변화 → 신사업 검토 후보 → 공시 근거 → 선택 범위 RAG 흐름을 시각적으로 검토한다. 실제 서비스는 기존 Django/DRF·Vue 3·PostgreSQL/pgvector 방향을 유지한다. 이 폴더는 서비스 구현이나 설계 승인 완료를 뜻하지 않는다.

## 자료 위치와 기준

| 자료 | 위치 / 용도 |
|---|---|
| Figma Make 원본 | [기업 신사업 분석 대시보드](https://www.figma.com/make/h7sv7zX8A7YF5P8wXDYiwA/%EA%B8%B0%EC%97%85-%EC%8B%A0%EC%82%AC%EC%97%85-%EB%B6%84%EC%84%9D-%EB%8C%80%EC%8B%9C%EB%B3%B4%EB%93%9C?t=zELSSk6693D71YAp-1) |
| ERD 공유 화면 | [INDUSTRY RADAR ERD](https://dbdiagram.io/e/6b17c4ef7fe2b5c71242613f/6b17c9bd7fe2b5c71242b7cd) |
| 첨부 소스 | [prototypes/figma-make](../../prototypes/figma-make/) — ZIP에서 추출한 React 원본 |
| 원본 파일 목록·해시 | [figma-make.manifest.json](../../prototypes/figma-make.manifest.json) |
| 실행·관리 안내 | [prototypes/README.md](../../prototypes/README.md) |
| 화면·동작·전환 분석 | [FIGMA_ANALYSIS.md](FIGMA_ANALYSIS.md) |
| 저장 설계 근거 | [ERD.md](../ERD.md) |
| 편집 가능한 ERD | [ERD.dbml](../ERD.dbml) |
| HTTP 계약 | [API.md](../API.md) |
| Swagger 명세 | [openapi.yaml](../openapi.yaml) |
| 이전 정합성 검토 | [OPENAPI_REVIEW.md](../OPENAPI_REVIEW.md) |
| 앱 책임 / 개발 순서 | [ARCHITECTURE.md](../ARCHITECTURE.md) / [DEVELOPMENT_PLAN.md](../DEVELOPMENT_PLAN.md) |

Figma와 ERD 링크는 사용자가 제공한 공유 위치다. ERD URL은 제공된 iframe의 src에서 추출했다. 이번 분석은 첨부 ZIP과 PNG 기준이며, 온라인 공유 화면의 최신 내용·접근 권한과 로컬 자료의 일치 여부는 확인하지 않았다.

## ERD 미리보기

![INDUSTRY RADAR ERD](ERD.png)

[원본 크기로 보기](ERD.png). 첨부 PNG를 변환·리사이즈하지 않고 복사했다. 2042×2813, 445,498 bytes다. 원본과 복사본의 SHA-256은 모두 `ead569270ca394a2b30192bce1b439807d1bb5fab6abf3cbe6f22e6115939f62`다. Markdown 뷰어의 표시 폭 축소는 파일 해상도 변경과 다르다.

이미지에는 도메인 7개와 Django 기본 인증·권한·세션 8개, 총 15개 테이블이 보인다. 판독 가능한 테이블/필드·주요 타입·nullable 표시와 DBML 사이에서 새로운 명백한 불일치는 발견하지 못했다. 이미지의 도메인 PK bigint, auth.User PK integer, 두 vector(1536), report self FK 및 reviewed_by nullable을 확인했다. 선이 겹치는 전체 관계와 모든 인덱스/조건부 UNIQUE/삭제 동작을 PNG만으로 완전 검증했다고 보지는 않는다.

특히 조건부 UNIQUE, JSON 내부 source ID 검증, Django PROTECT, 부분 날짜 정렬 및 활성 청크 세트 검증은 이미지로 충분히 표현되지 않는다. 반드시 ERD.md와 ERD.dbml의 주석을 함께 읽는다. filed_at_precision 저장 위치 등 기존 미정 사항도 이미지가 해결하지 않는다. 세션 테이블 표시 역시 현재 인증 기능 구현 완료를 뜻하지 않는다.

## dbdiagram.io에서 보기

1. [dbdiagram.io](https://dbdiagram.io/)에서 새 다이어그램을 연다.
2. 예제 코드를 지우고 [ERD.dbml](../ERD.dbml) 전체를 붙여넣는다.
3. 도메인/기본 Django 테이블 그룹, 컬럼의 Note와 파일 상단 제약 주석을 같이 검토한다.
4. 팀 합의로 DBML이 바뀌면 PNG를 새로 내보내고 변경 내용을 함께 기록한다. 이미지에 맞추려고 원본 설계 문서를 임의로 바꾸지 않는다.

ERD.md는 설계 근거, DBML은 편집 가능한 구조, PNG는 그 시점의 시각 자료로 유지한다. DBML에서 내보낸 SQL을 검토 없이 migration 대신 실행하지 않는다.

## Swagger Editor에서 보기

1. [Swagger Editor](https://editor.swagger.io/)에서 File → Import file로 [openapi.yaml](../openapi.yaml)을 연다. 또는 편집기에 YAML 전체를 붙여넣는다.
2. accounts 5개, companies 2개, industry_radar 6개, benchmark 2개, 총 15개 API를 확인한다.
3. 필수/선택·nullable·enum·세션·POST CSRF·공통 오류와 화면별 데이터를 대조한다.
4. 미확정 사항은 [OPENAPI_REVIEW.md](../OPENAPI_REVIEW.md)와 [FIGMA_ANALYSIS.md](FIGMA_ANALYSIS.md)에 따라 먼저 합의한다.

현재 명세는 설계 단계다. 온라인 Editor의 Try it out으로 로컬 세션 인증이 된다고 가정하지 않는다. 실제 개발 시 `/api/schema/`, `/api/docs/`, `/api/redoc/`를 drf-spectacular로 연결하는 안내는 OPENAPI_REVIEW.md에 있다. 이번에는 해당 경로를 구현하지 않았다.

## 디자인 활용 방법과 실제 서비스의 차이

원본의 네이비 히어로, 블루 버튼, 흰색 카드, 네 가지 분석 탭, 키보드 탭 이동, 근거→질문 모달 전환과 모바일 레이아웃을 Vue 구현의 참고로 사용한다. SVG path·색상·간격·폰트 선언·기본 CSS는 재사용 후보지만 JSX, React 훅과 Figma 전용 Vite 플러그인을 frontend에 복사하지 않는다. Tailwind 4도 실제 서비스의 승인된 의존성이 아니므로 기존 CSS로 스타일을 옮기는 방안을 우선한다.

프로토타입은 삼성전자/LG화학/포스코홀딩스/현대자동차 4개의 고정 예시, 가상 보고서 연도·유사도·사건·인용과 정해진 질문 응답을 사용한다. 검증한 자동차부품 기업/공시·실제 추천/RAG 결과가 아니다. 이메일 인증, 산업 필터, 주요 사업/제품 표시 등 기존 API와 맞지 않는 부분은 새 기능이나 DB 필드를 자동 추가할 근거가 아니다.

원본 ZIP 안의 AGENTS.md/CLAUDE.md와 `.figma` 실행 안내는 Figma 환경에서 쓰던 **보관 자료**다. 이번 작업의 사용자 요청이나 저장소 루트 AGENTS.md를 대체하지 않는다. 그 안의 이미 실행 중인 서버, 설치·빌드·배포 지시는 이번에 수행하지 않았다.

실제 개발은 분석 문서의 필수 합의 항목을 해결한 뒤 DEVELOPMENT_PLAN의 작은 기능 단위 순서로 시작한다. 이번 정리는 Vue 전환·기능 구현·라이브러리 설치·commit/push를 포함하지 않는다.
