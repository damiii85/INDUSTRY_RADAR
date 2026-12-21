# 배포 공통 준비

최초 준비는 `origin/develop`의 `301559a` 기준이며, 현재 [Vercel 프론트 + AWS EC2 API·Docker DB](DEPLOYMENT_AWS_VERCEL.md)를 실제 HTTPS 주소로 연결했다. API 실행 기준은 병합한 master `d82cd01`이다. AWS 무료 혜택은 미확인이며 구매 도메인 대신 무료 DNS 호스트를 사용한다. 소셜·AI 키와 운영 정책은 아직 미설정이다. 아래는 같은 서버에서 Vue와 API를 함께 제공할 때의 공통 구성이다. 개발용 `docker-compose.yml`과 기존 `.env`·DB는 유지한다.

## 실행 구조

`Dockerfile`은 Vue를 빌드한 뒤 Django와 함께 묶는다. Gunicorn이 API를 처리하고 WhiteNoise가 빌드된 Vue 파일을 제공한다. Nginx 같은 신뢰하는 HTTPS 프록시가 실제 도메인·TLS를 담당한다. `/api/`와 화면을 같은 도메인에서 제공하며 비교·정책·동의 관리 화면도 직접 접속과 새로고침을 지원한다. 없는 API/자산은 404로 남긴다.

운영 의존성은 `deploy/requirements.txt`의 Gunicorn과 WhiteNoise다. 개발 의존성은 변경하지 않는다. 개발 서버 `runserver`는 운영에서 사용하지 않는다.

## 서버·도메인을 정한 뒤

1. 서버의 코드 루트에서 `deploy/.env.example`을 **새 파일** `deploy/.env`로 복사한다. 개발용 루트 `.env`는 덮어쓰지 않는다.
2. `DJANGO_DEPLOY_HOST`에 프로토콜·포트 없는 실제 도메인, `DJANGO_SECRET_KEY`에 별도 운영 키, DB에 별도 운영 계정·암호를 지정한다. 예시는 사용 가능한 자격 증명이 아니다. `python -c "import secrets; print(secrets.token_urlsafe(64))"`로 키를 만들고 안전하게 저장한다.
3. DNS와 인증서를 준비하고 `deploy/nginx.conf.example`의 도메인·인증서 경로를 맞춘다. 이 파일은 호스트에 설치한 Nginx용 예시이며 인증서를 자동 발급하지 않는다. 앱 포트는 루프백에만 열고 프록시가 `X-Forwarded-Proto`를 덮어써야 한다.
4. 운영 DB를 준비하고 첫 기동 전 백업·복원 계획을 확인한다. Compose는 **개발과 다른 프로젝트/volume**에 빈 DB를 생성한다. 기존 587건 DB를 자동 복사하거나 덮어쓰지 않는다. 이미 수집된 데이터를 운영에 넣는 절차는 아래 별도 항목을 따른다.

```sh
docker compose --env-file deploy/.env -f compose.deploy.yml build
docker compose --env-file deploy/.env -f compose.deploy.yml up -d --wait
docker compose --env-file deploy/.env -f compose.deploy.yml exec web python backend/manage.py check --deploy
```

컨테이너는 운영 설정 점검 → `migrate --noinput` → Gunicorn 순서로 실행한다. 마이그레이션 실패 시 서버를 열지 않는다. 운영에서는 migration 전 별도 DB 백업이 필요하며, 이미지 버전만 되돌리는 것으로 스키마 변경이 복구되지는 않는다. 여러 웹 인스턴스를 동시에 시작할 때는 migration을 단일 배포 단계로 분리해야 한다.

현재 HSTS는 1시간이며 includeSubDomains/preload는 비활성이다. 다른 서브도메인의 HTTPS 준비를 확인하지 않고 강제하지 않으므로 `check --deploy`에서 해당 권장 경고 2개가 남을 수 있다. 실제 결과를 확인하고, 모든 서브도메인·장기 운영 정책이 확정된 뒤 변경한다.

`compose.deploy.yml`의 DB는 외부 포트를 열지 않고 private Docker 네트워크에서만 통신하므로 DB TLS를 비활성화한다. 관리형 원격 DB를 사용할 때는 이 Compose DB 대신 제공자의 연결 정보를 사용하고 `DB_SSLMODE=require` 또는 인증서 검증 모드를 설정한다. 앱 포트·프록시 예시는 기본 `10000`으로 맞춰져 있어 포트를 바꾸면 둘 다 수정한다.

이미지에는 `.env`, DB dump, 원문, 백업, `temp/`가 포함되지 않으며 빌드 context에서도 제외한다. API 키·운영 설정을 이미지 빌드 인수로 전달하지 않는다. Docker에 실제로 전달될 제외 목록은 `.dockerignore`를 확인한다.

## 로그인·정책·외부 AI

초기 운영 설정은 각 소셜 제공자의 설정 3개를 모두 비워 비활성화할 수 있다. 활성화할 때는 제공자 콘솔과 운영 환경변수에 아래 URI를 똑같이 등록한다. 일부만 입력하거나 로컬 HTTP callback을 사용하면 운영 서버가 설정 오류로 중단한다.

```dotenv
GOOGLE_REDIRECT_URI=https://실제도메인/api/accounts/google/callback/
KAKAO_REDIRECT_URI=https://실제도메인/api/accounts/kakao/callback/
```

`PRIVACY_CONTACT_EMAIL`은 팀이 정한 공개 문의 주소로 설정한다. 연락처·보관/삭제 절차·GMS의 외부 처리 조건은 [개인정보 동의 기록](PRIVACY_CONSENT.md)의 미확정 항목을 먼저 확정해야 한다. 실제 사용자 동의를 대신 생성하지 않는다.

GMS/DART 키와 모델은 초기 예시에서 비워 둔다. 실제 검증된 설정만 운영 비밀 환경변수로 넣는다. 시작이나 빌드 중 수집·외부 AI 호출은 실행하지 않는다. 운영 설정은 회원별 AI 일일 제한을 활성화하지만 전체 계정의 공급자 비용 상한을 보장하지는 않는다. 기존 `develop`의 7일 refresh 정책과 동의 검사 인증을 유지하며, 이전 배포 브랜치의 로그인 만료 정책은 섞지 않는다.

Gunicorn 접근 로그는 쿼리 문자열을 제외하며 예시 Nginx 접근 로그는 비활성이다. 실제 선택한 프록시/플랫폼에서도 소셜 callback의 code/state를 기록하지 않도록 맞춘다.

## 데이터와 실제 검증

개인 PC 간 복사는 [DB 이전 안내](DB_TRANSFER.md)를 따른다. **전체 DB 백업은 계정·질문·게시물 등을 포함**하므로 공개 배포 DB에 그대로 넣지 않는다. 공개 기업·보고서·승인 근거만 옮길 데이터 범위와 사용자/검토자 FK 처리를 정한 뒤 별도 빈 DB에서 검증한다. [팀원용 공개 데이터 백업](TEAM_DATA_RESTORE.md)은 57건 범위이며 집 PC 587건을 대체하지 않는다. 원문이 필요한 기능은 `data/raw/`를 별도 보관해야 하고 컨테이너 재생성 시 사라지는 쓰기 계층에만 보관하지 않는다.

도메인 확정 후 확인할 항목:

- HTTPS 홈·기업 비교·저장 보고서·정책/동의 관리 주소 직접 접속과 새로고침, CSS/JS.
- 회원가입 동의 → 일반/소셜 로그인 → 새로고침 유지 → 동의 철회·로그아웃, CSRF와 Secure 쿠키.
- 기업 검색·비교의 수치/출처, 승인 근거·RAG 응답과 실제 참조 문서.
- 잘못된 Host 거부, HTTP→HTTPS, 없는 API/asset 404, callback 쿼리 로그 제외.
- 운영 DB 백업·별도 DB 복원과 실제 수량 대조, 서버 재시작 후 데이터 유지.

실제 HTTPS 도메인 로그인, 제공자 콘솔 설정, 외부 AI 호출, 선택한 서버의 방화벽·인증서는 공통 준비만으로 검증되지 않는다.

## 로컬 검증 결과 — 2026-12-22

- 원격 develop `301559a`에서 `feature/deployment-ready`를 만들었다. 이전 브랜치의 로컬 `.env.example` 변경과 배포 파일은 `temp/before-develop-20261222/`에 보존했다. 루트 `.env`는 변경하지 않았다.
- 기존 개발 DB 백업 후 대기 중인 migration 7개를 적용했다. 기업 121개·공시 587건·청크 4개는 적용 전후 동일하다. 팀원용 57건 백업을 복원하지 않았다.
- Node 24.18.0으로 Vue 빌드, Linux 운영 이미지 빌드, 별도 임시 DB/웹 Compose 기동 및 healthcheck가 통과했다.
- 격리된 DB에서 회귀 테스트 327개 중 325개 통과, 유료 외부 API 선택 테스트 2개 건너뜀. 처음에는 평가용 docs가 이미지에서 제외되어 2개 파일 오류가 있었고, 재검증 시 docs를 읽기 전용으로 연결해 통과했다. 운영 이미지에 개발용 평가 fixture는 포함하지 않는다.
- 실제 Gunicorn/WhiteNoise HTTP에서 화면 직접 접속·정적 JS·Host 거부·HTTPS 리다이렉트·frame 차단 헤더를 확인했다. 가상 테스트 계정으로 가입·로그인·CSRF 거부·Secure/HttpOnly 쿠키·refresh·로그아웃이 통과했다. 로컬에서 신뢰 프록시 헤더를 보내 검사했으며 실제 TLS/브라우저/외부 로그인 검증은 아니다.
- 가짜 OAuth callback 요청의 code/state 쿼리가 접근 로그에 남지 않는 것을 확인했다. 실제 제공자/AI API는 호출하지 않았다.
- `check --deploy`: 오류 없음, 서브도메인 HSTS·preload 권장 경고 2개. `makemigrations --check --dry-run`: 변경 누락 없음.
- 별도 기존 문서 정합성 검사 `config/tests/test_domain_migrations.py`는 develop에도 남아 있는 ERD 불일치로 실패한다. `InsightPost.view_count`가 ERD에서 빠져 있고 검사 대상 수가 과거 9개에 고정돼 있다(현재 문서 15개). 이번 배포 변경에서는 기존 모델·ERD·이 검사를 수정하지 않았다.

참고: [Django 배포 점검](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [Gunicorn 설정](https://gunicorn.org/reference/settings/) · [WhiteNoise](https://whitenoise.readthedocs.io/en/stable/).
