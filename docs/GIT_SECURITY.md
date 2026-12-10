# Git 협업·보안 설계 v2

2026-12-10. 문서·공유 승인 범위이며 구현·운영 설정 완료 보고가 아니다.

## 협업

feature/*·fix/*·docs/*·refactor/*에서 작업하고 develop MR로 통합, 최종 develop→master/main MR을 사용한다. 보호 브랜치 직접 push·강제 push·원격 설정 변경·이력 재작성은 하지 않는다. 현재 문서 공유는 docs/official-design-14days이다. release/hotfix는 2인 14일 MVP에서 생략한다. 메시지는 `feat: [IR-COMM-01] 기업 연결 게시글 API 구현`처럼 목적과 기능 ID를 쓴다.

한 기능의 API·화면·테스트·계약을 검토 가능한 작은 단위로 묶는다. 상대 리뷰에서 변경 이유·실제 검증·미실행·위험을 확인한다. 공통 모델·설정·API는 수정 전에 공유하고 변경 문서와 구현을 같은 MR에서 갱신한다. 충돌 시 원인·양쪽 의도 확인→수동 해결→관련 검증→MR에 기록한다. 종료 시 브랜치 용도·커밋 캡처·배운 점·지켜진 규칙을 README에 실제 기록으로 추가한다.

companies 모델/migration은 B, industry_radar 분석은 A가 소유한다. 커뮤니티도 같은 industry_radar 앱이므로 B의 변경은 A와 순서를 예약하고 최신 migration 뒤 생성한다. 기존 vector/auth migration 삭제·재번호·fake·DB 초기화로 충돌을 피하지 않는다. 데이터 처리는 각자 독립 DB와 같은 manifest를 사용한다.

공식 제출 프로젝트명은 12-pjt, 대표 계정의 팀 저장소·강사 Maintainer는 공식 PDF pp.4/17 조건이다. 현재 origin finalpjt는 보존하며 제출 저장소 생성·대표 계정·이력 전달 방식은 별도 확인한다. 이 문서 push가 공식 제출 완료를 뜻하지 않는다.

## 키·데이터

DART_API_KEY, GMS_KEY, DJANGO_SECRET_KEY, DB_PASSWORD와 연결 정보는 서버 .env에 둔다. 기존 .env를 덮어쓰지 않는다. .env.example은 이름과 안전한 예시만, .gitignore는 .env·venv·node_modules·원문·processed·캐시를 제외한다. 프론트 VITE_*에는 공개 가능한 URL/표시 설정만 둔다. 인증키가 포함된 URL·provider body·질문 원문·암호를 로그에 남기지 않고 request_id·usage·안전 code만 기록한다.

공식 PDF 원본을 저장소에 복제하지 않는다. 사용자가 master의 outputs에 제공한 Word/Excel 양식은 원본 그대로 보존하고 작성본을 분리한다. 작성본의 노출 범위와 원문/fixture 재배포 조건을 확인한다. GitLab 접근 제어가 데이터 이용 허락을 자동 보장하지 않는다.

## 인증·인가

기존 세션+CSRF를 권고하며 최종 인증 방식은 팀/배포 origin 확인 전 미정이다. 세션은 기본 User·HttpOnly 쿠키·서버 폐기 재사용에 유리하고 토큰은 외부/모바일 클라이언트에 편하지만 보관·폐기·만료 정책이 추가된다. JWT 추가 의존성은 현재 도입하지 않는다.

익명은 공개 기업·공시·커뮤니티 읽기, 회원은 추천/RAG·글/댓글 쓰기, 수정/삭제는 작성자만 허용한다. 관리자는 운영 승인/비활성화 명령을 사용하고 게시물 숨김은 별도 운영 권한으로 수행한다. 일반 API에서 is_staff라고 타인 작성자 권한을 자동 우회하지 않는다. serializer에서 request.user로 작성자를 결정한다.

모든 unsafe POST/PATCH/DELETE에 CSRF, 익명 가입/로그인에도 명시 보호, 로그인 CSRF 회전·로그아웃 세션 폐기를 검증한다. DRF의 기본 익명 403과 기존 401 계약은 구현에서 JSON 예외 정책을 맞춰야 한다. 세션 앱·미들웨어는 아직 미구현이다.

## 입력·외부 호출·운영

형식·길이·알 수 없는 필드·FK 소속·본문 크기·페이지 범위를 서버 검증한다. 공개 텍스트는 escape하고 사용자 HTML·임의 원문 URL·임베딩 입력을 신뢰하지 않는다. ZIP 경로/압축 크기, XML 외부 엔티티/DTD/네트워크 차단, 모델 출력 스키마·인용 검사를 유지한다. 공시 내부 지시는 실행하지 않는다.

수집은 운영자 관리 명령·타임아웃·호출 제한·재개, 온라인 AI는 회원별 throttle·중복 방지·usage를 둔다. 단일 프로세스 throttle을 전역 보장으로 쓰지 않는다. CORS allow-all·csrf_exempt로 우회하지 않는다. 개발은 같은 호스트 이름, 운영은 같은 HTTPS origin을 우선하고 CSRF trusted origins·Secure/SameSite·DEBUG=False·ALLOWED_HOSTS·DB 비공개·백업은 배포 시 실제 검증한다. 외부 배포 완료나 보안 인증을 주장하지 않는다.
