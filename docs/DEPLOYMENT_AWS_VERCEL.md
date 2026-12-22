# Vercel 프론트 + AWS EC2 API·Docker DB

## UI·AI 통합 배포 준비 (2026-12-22)

`fix/release-ui-ai-integration`은 master `2ee153a`의 채팅·팝업 UI와 develop `1c0dbe4`의 AI 인용 검증·명시적 재실행을 통합한다. 충돌한 EvidenceChat, RagChatPanel, MyPage는 master의 UI와 동작을 유지한다. 비교 화면에는 재실행 상태·확인 동작을 추가한다. 운영 배포 완료 기록은 아니다.

API Dockerfile에 `docs/data/operating_facts_2025.json`을 포함하고 `.dockerignore`에서는 이 공개 파일만 예외로 허용한다. 지표 수집 명령은 원문·해시·표 셀 검사를 그대로 수행하며 이미지 빌드나 시작 시 자동으로 실행하지 않는다. DB 스키마 변경은 없다.

사용자가 운영 서버에서 연결 재무 551건·별도 재무 554건을 신규 저장했고, 운영 지표는 22개를 검증해 기존 9개에 13개를 추가했다. 재배포 직전에 이 보강 데이터를 포함한 새 백업을 생성한다. 기존 `industry-radar-deploy` 프로젝트와 DB 볼륨, `shared/production.env`, 공시 원문 마운트를 유지하고 웹 이미지와 프론트를 함께 갱신한다. 컨테이너 `/tmp`의 임시 지표 파일은 영구 저장 경로가 아니므로 새 이미지에는 위 공개 파일을 포함한다.

## AI 전략 추천 409 확인 (2026-12-22)

`이 분석의 실행 기록을 확인해 주세요.`와 409 `strategy_request_incomplete`는 같은 조건의 과거 미완료 기록에 대한 재호출 차단이다. 코드가 빠졌다는 의미가 아니며 최초 실패 원인은 해당 `AIUsageEvent.safe_error_code`로 확인해야 한다. 로컬 .env와 운영 shared/production.env는 독립적이다.

운영 DB를 삭제하거나 실패 기록을 지워 우회하지 않는다. 최초 실패가 HTTP 401이면 GMS 키·권한, 404이면 모델/경로, timeout이면 호출 완료 여부와 프록시 시간을 확인한다. 키 값이나 요청 헤더는 로그·채팅에 출력하지 않는다.

수정 브랜치 `fix/strategy-retry-state`는 첫 실패/기존 409 응답에 본인 요청의 event_id/status/last_error_code/retry_allowed를 제공한다. 확정 실패 기록에 대해 `retry_event_id`를 명시하면 기존 기록을 유지하고 별도 과금·한도 기록으로 재실행한다. 완료된 결과는 캐시를 재사용하며, 타임아웃/과금 불명/진행 중 요청은 재실행하지 않는다. 프론트는 원인 코드와 호출 비용 증가 확인을 보여준다. 스키마 변경은 없다. 이 수정은 프론트와 API 양쪽에 반영해야 하며, 이 문서 추가 자체가 운영 배포 완료를 의미하지 않는다.

### 실제 원인과 데이터 보강

운영 컨테이너에는 Git master와 다른 인용 스키마가 들어 있었다. `quote.enum=[source.text]`를 포함하는 anyOf가 금융 JSON의 따옴표를 문자열 제약에 넣어 GMS strict 출력에서 HTTP 400으로 거부되었다. 기본 진단 요청은 200이었으나 실제 전략 스키마만 실패했다. 사용자가 원본 파일 백업 후 컨테이너 내 스키마를 출처 ID만 생성하도록 변경하고, 서버에서 원문을 연결하는 검증과 처리 버전을 적용·재시작하여 분석 성공을 확인했다. 이 컨테이너 긴급 수정은 이미지 재생성 전에 저장소 코드로 통합해야 한다.

삼성전자 2025년 사업보고서는 존재했으나 운영 API의 재무와 운영 지표가 비어 있었다. 사용자가 `collect_company_financials --stock-codes 005930 --from-year 2021 --to-year 2025 --scope OFS --apply`로 5개 스냅샷을 생성했다. `docs/data/operating_facts_2025.json`의 삼성전자 9개 항목을 `prepare_facts`로 운영 원문 ZIP/블록 해시/실제 표 셀과 다시 대조한 후 `save_facts`로 저장했다. 운영 API의 재무 ready/운영 지표 9건을 확인했고, 사용자가 재비교 후 삼성 재무·운영 지표와 신사업 검토 후보 표시를 확인했다. 감사보고서/사업보고서의 회계 기준 차이는 유지하여 차이 계산을 보류한다.

수정 브랜치의 후속 전략 입력은 선택 기업·공시번호·활성 parser·ready·원문 해시가 일치하는 제품/연구개발/생산/시장 본문을 기업당 최대 4개 추가한다. 전체 입력 근거는 최대 20,000자이며 원문 ID만 스키마에 넣고 실제 인용문은 서버가 연결한다. 추가 본문도 캐시 키와 호출 후 재검증에 포함한다. 이 입력 확장 및 재시도 API/UI는 아직 운영 컨테이너에 반영되지 않은 로컬 변경이다. 신사업 후보를 강제로 만들거나 회사 규모를 성공 가능성으로 해석하지 않는다.

Vercel 프론트와 서울 리전 Ubuntu EC2의 API·Docker DB를 연결하는 구성이다. 구매 도메인 대신 무료 DNS 호스트를 사용한다. 크레딧 화면의 잔액은 $0이며 EC2 무료 혜택 적용 여부는 미확인이다. 아래 예시 도메인은 실제 주소와 구분한다.

## 연결에 사용하는 실제 주소

| 구분 | 값 |
|---|---|
| Vercel 프로젝트 | `industry-radar` |
| 고정 프론트 주소 | `https://industry-radar-opal.vercel.app` |
| API HTTPS 호스트 | `https://3-37-55-176.sslip.io` |
| API 코드 기준 | 병합한 master `d82cd01` |
| EC2 릴리스 | `/home/ubuntu/industry-radar/releases/d82cd01` |
| 운영 환경변수 | `/home/ubuntu/industry-radar/shared/production.env` — Git 제외 |

API는 구매 도메인 대신 현재 EC2 IP에 연결되는 sslip.io 호스트를 사용한다. EC2 중지/재시작으로 공인 IP가 바뀌면 API 호스트·인증서·프론트 rewrite도 다시 맞춰야 한다. 별도 Elastic IP나 유료 DNS 자원은 생성하지 않았다.

Vercel CLI 69.6.1의 첫 배포는 자동으로 Production에 배정됐다. 이후 정식 갱신은 `frontend`에서 `npx vercel@69.6.1 --prod`로 수행한다. CLI가 만든 `.env.local`의 OIDC 토큰과 `.vercel` 정보는 `frontend/.gitignore`로 제외하며 파일 내용을 공유하거나 EC2에 전달하지 않는다.

## 최종 구조

```text
브라우저 → Vercel(Vue)
            /api/* 프록시 → HTTPS EC2 Nginx → Django/Gunicorn
                                                    ↓
                                       PostgreSQL + pgvector 컨테이너
                                                    ↓
                                             EC2 EBS의 DB volume
```

Docker DB를 EC2에서 실행한다. RDS는 처음부터 필요하지 않으며 추후 별도 DB로 이전할 때 선택할 수 있다. DB는 인터넷에 열지 않고 앱과 Docker 네트워크로 연결한다. 집 PC의 기존 DB와 EC2의 DB는 별개이며 자동으로 동기화되지 않는다.

브라우저의 API 요청은 항상 Vercel의 `/api/`로 보낸다. 별도 CORS 라이브러리나 브라우저의 교차 사이트 쿠키에 의존하지 않는 구조다. 외부 프록시에서 Cookie/Set-Cookie·Origin·Host·리디렉션 처리는 실제 배포에서 검증해야 한다. Vercel의 외부 프록시 제한은 120초이며, 더 긴 동기 AI 요청은 실패할 수 있다. Gunicorn timeout만 늘려서는 해결되지 않는다.

## 1. 먼저 확인할 AWS 항목

AWS 콘솔에서 Billing and Cost Management → Free Tier / Credits / Bills를 확인한다. 화면에 표시된 계정 플랜, 크레딧 잔액과 만료일, EC2에 적용되는 혜택을 기준으로 한다. 기존 계정이라는 이유로 무료라고 판단하지 않는다. 유료 플랜의 Budget 알림은 자동 지출 차단 기능이 아니다.

무료 혜택이 없으면 인스턴스 실행 시간·EBS·공인 IPv4·전송량 등에 비용이 발생할 수 있다. 계정의 실제 혜택과 비용 범위를 확인하기 전 EC2를 생성하지 않는다. 처음에는 EC2 한 대로 구성하며 RDS·로드밸런서·NAT Gateway는 만들 필요가 없다.

EC2 생성 시 다음을 실제 콘솔에서 결정한다.

- 리전과 OS: 한국 시연이면 서울 리전, Ubuntu 24.04 LTS x86_64를 후보로 한다.
- 인스턴스: 해당 계정에 무료/크레딧 적용되는 종류를 확인한다. Django와 PostgreSQL을 함께 실행하므로 메모리가 적으면 OOM이 날 수 있다. 메모리 여유가 있는 종류의 비용과 혜택을 비교한다.
- 디스크: 암호화된 EBS와 백업 보관 공간을 확인한다. volume은 백업이 아니며 EC2 종료 시 루트 EBS 삭제 옵션을 확인한다.
- 보안 그룹: SSH 22는 본인 IP만 허용하고 HTTP 80·HTTPS 443만 서비스용으로 연다. DB 5432와 앱 10000은 외부에 열지 않는다.
- SSH 키는 본인 PC에서 안전하게 보관한다. AWS access key나 루트 자격 증명을 Django `.env`에 넣을 필요는 없다.

## 2. 도메인과 HTTPS

프론트는 Vercel이 발급하는 고정 프로젝트 주소 `radar-demo.vercel.app`을 사용할 수 있다. API에는 별도로 실제 소유·제어 가능한 호스트가 필요하다. 보유 도메인의 `api` 서브도메인 또는 신뢰할 수 있는 무료 DNS 서비스에서 발급한 호스트를 선택하고 DNS를 EC2 주소에 연결한다. 도메인 구매는 이번 준비 범위에 포함하지 않았다.

현재 Nginx 예시는 도메인 인증서 방식이다. EC2 IP나 AWS 기본 DNS 주소만 입력했다고 이 인증서 구성이 자동으로 작동하지 않는다. API를 HTTP로 공개해 Vercel과 EC2 사이에 로그인 정보를 평문으로 보내지 않는다. 도메인/IP 인증서 방식 선택과 발급을 먼저 완료해야 한다.

## 3. EC2 백엔드 준비

공식 안내에 따라 [Docker Engine + Compose](https://docs.docker.com/engine/install/ubuntu/)와 Nginx를 설치한다. Ubuntu 배포판 패키지를 쓸 때는 `docker.io`, `docker-compose-v2`, `docker-buildx`를 함께 설치하며 이미 설치한 Docker와 다른 패키지 계열을 섞지 않는다. 저장소를 SSH 등 본인의 인증으로 받되 GitLab 토큰을 명령행/문서/URL에 넣지 않는다. 배포 준비 브랜치는 `feature/deployment-ready`이며, clone할 원격 브랜치에 이 변경이 병합됐는지 확인한다. 정식 배포 시에는 MR로 통합한 master의 정확한 커밋을 사용한다. 앞서 전달한 EC2 스냅샷과 Git 배포 기준을 혼동하지 않는다.

EC2의 프로젝트 루트에서 `deploy/.env.example`을 새 `deploy/.env`로 복사한다. 기존 파일이 있으면 덮어쓰지 않는다. 키·비밀번호는 운영 전용으로 새로 정한다. 두 호스트의 의미는 다음과 같다.

```dotenv
DJANGO_DEPLOY_HOST=api.example.com
DJANGO_FRONTEND_HOST=radar-demo.vercel.app
```

개발 루트 `.env`는 EC2에 그대로 올리지 않는다. DB·Django 키·외부 AI 키는 Vercel이 아니라 EC2의 운영 환경변수에 둔다. 소셜 로그인 설정은 처음에는 비워 둘 수 있다.

EC2 전용 Compose는 API 이미지만 만들므로 Node/Vue 빌드가 생략된다.

```sh
docker compose --env-file deploy/.env -f compose.deploy.yml -f compose.aws.yml config --quiet
docker compose --env-file deploy/.env -f compose.deploy.yml -f compose.aws.yml build
docker compose --env-file deploy/.env -f compose.deploy.yml -f compose.aws.yml up -d --wait
docker compose --env-file deploy/.env -f compose.deploy.yml -f compose.aws.yml exec web python backend/manage.py check --deploy
```

첫 시작은 빈 운영 DB에 migration만 적용한다. `deploy/nginx.conf.example`의 호스트·인증서 경로를 실제 API 호스트로 바꾸고 `nginx -t`로 검사한 뒤 적용한다. 인증서 발급 전에는 HTTPS 설정을 먼저 활성화해 Nginx를 깨뜨리지 않는다. 앱 포트는 EC2 루프백에만 노출된다.

## 4. Vercel 프론트 설정

도메인이 정해지면 `deploy/vercel.json.example`을 `frontend/vercel.json`으로 복사하고 `api.example.com`을 실제 HTTPS API 호스트로 바꾼다. 이 파일은 JSON 템플릿이며 환경변수 문자열을 자동 치환하지 않는다. API 프록시가 화면 rewrite보다 먼저 적용돼야 한다.

Vercel 프로젝트 설정:

| 항목 | 값 |
|---|---|
| Root Directory | `frontend` |
| Framework | Vite |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Node.js | 프로젝트 `.nvmrc`와 호환되는 24.x |
| 앱 비밀 환경변수 | 없음. DB/GMS/소셜 시크릿은 EC2에만 설정 |

GitLab은 SSAFY 자체 호스트 `lab.ssafy.com`이다. Vercel의 일반 Git 연동에서 바로 보인다고 가정하지 않는다. Vercel 공식 안내의 Self-Managed GitLab 경로는 GitLab CI/CD에서 CLI로 build/prebuilt 배포하는 방식이다. 본인 PC의 Vercel CLI에서 프리뷰를 배포할 수도 있다. 고정 프런트 주소와 실제 HTTPS 연결 검증은 [확인 기록](#이번에-확인한-범위)에 있다.

고정 프론트 호스트를 정한 뒤 EC2의 `DJANGO_FRONTEND_HOST`와 일치시킨다. 임의 프리뷰 주소 전체를 `*.vercel.app`으로 허용하지 않는다. 다른 프리뷰 주소에서는 인증이 제한될 수 있다.

## 5. 데이터 이전과 로그인 확인

집 PC의 기존 587건 DB는 유지한다. 현재 전체 백업 `temp/backups/after-develop-301559a.dump`는 개인 PC 보존용이며 계정·세션 등의 회원 데이터도 포함할 수 있다. 공개 서버에는 데이터 범위와 계정/검토자 FK 처리를 정한 뒤 공개 기업·공시 데이터만 별도 새 DB로 이전한다. 팀원용 57건 백업으로 집 DB를 덮어쓰지 않는다.

개인 PC 간 전체 복원은 [DB 이전 안내](DB_TRANSFER.md), 현재 데이터 구분은 [팀원 데이터 안내](TEAM_DATA_RESTORE.md)를 따른다. 이번에는 사용자가 기업·공시·공개 분석만 이전하고 계정·게시물은 새로 시작하도록 선택했다. `export_public_data`는 공개 모델 12개만 허용하고 검토자 계정 FK를 제외한다. 기존 승인 상태를 바꾸거나 원본 DB를 수정하지 않는다.

```sh
python backend/manage.py export_public_data --output temp/public-data.jsonl.gz
```

출력 파일은 덮어쓰지 않는다. JSONL은 한 행씩 읽을 수 있어 1GB 서버에서 전체 JSON을 메모리에 올리는 문제를 피한다. 복원 대상은 migration을 적용한 별도 빈 DB여야 하며, 파일 해시와 모델 allowlist·건수를 확인한 뒤 Django `loaddata`로 읽는다. 전체 DB 덤프를 선별 fixture 대신 쓰지 않는다.

원문 ZIP은 fixture에 포함되지 않는다. 보고서에 연결된 원문만 상대 경로와 SHA256을 확인해 따로 전달한다. `PUBLIC_RAW_DIR`을 원문 디렉터리로 설정하면 AWS용 Compose가 `/app/data/raw`에 읽기 전용으로 연결한다. 운영 수집·원문 변경 작업은 별도 관리 절차로 진행한다.

Vercel을 통해 소셜 로그인을 할 때 callback은 **프론트 주소**로 등록한다. 실제 값으로 소셜 콘솔과 EC2의 운영 환경변수를 함께 맞춘다.

```dotenv
GOOGLE_REDIRECT_URI=https://radar-demo.vercel.app/api/accounts/google/callback/
KAKAO_REDIRECT_URI=https://radar-demo.vercel.app/api/accounts/kakao/callback/
```

프록시를 통해 로그인 시작 → state 쿠키 → callback → refresh 쿠키 → Vue 화면 복귀까지 같은 브라우저 주소에서 확인한다. 현재 쿠키에 Domain을 강제로 추가하지 않는다. 응답에 `Cache-Control: no-store`가 유지되고 프록시가 인증 응답을 캐시하지 않는지도 점검한다.

먼저 정책·기업 검색·일반 로그인·CSRF·refresh·로그아웃을 확인한 뒤 제공자 설정을 추가한다. AI 호출은 별도 동의·지원 모델·계정 할당량을 확인한 다음 실행한다. 팀 문의 주소·삭제 절차·외부 AI 처리 조건은 공개 운영 전에 확정한다.

Vercel 프로젝트와 AWS HTTPS API·새 DB는 준비됐다. 소셜 제공자·외부 AI 키는 아직 비워 두었으며 팀 문의 주소·외부 처리 조건·실제 가입/소셜/AI 시나리오는 공개 운영 전에 확정·검증해야 한다.

## 이번에 확인한 범위

2026-12-22 로컬에서 API 전용 이미지 빌드, AWS용 Compose 병합과 별도 테스트 DB 기동/healthcheck를 확인했다. 설정 검사 9개와 화면 경로 검사 4개가 통과했다. 실제 API 컨테이너에서 고정 프론트 Origin의 CSRF 요청은 인증 단계까지 통과하고, 다른 Origin은 403으로 차단됐다. 정책의 no-store·Secure CSRF 쿠키·API 이미지의 Vue 미포함도 확인했다. Vercel 템플릿은 JSON 구문 검사만 수행했으며 실제 플랫폼 배포 검증은 아니다. 테스트 컨테이너는 종료하고 volume을 보존했다.

EC2에서는 Docker 29.1.3, Compose 2.40.3, Docker/Nginx 서비스 active를 확인했다. 메모리 약 909MiB에 2GiB swap을 추가하고 `/etc/fstab`에 등록했다. 키 파일은 로컬 소유자만 읽도록 권한을 수정했으며 키 내용을 읽거나 업로드하지 않았다. 기존 S3와 개발 DB는 변경하지 않았다.

원격 develop을 다시 fetch해 `301559a`임을 확인한 뒤 로컬 배포 변경을 포함한 API 코드 173개 파일을 별도 archive로 전달했다. 서버 릴리스 경로는 `/home/ubuntu/industry-radar/releases/301559a-prep-20261222`다. `.env`·DB·원문·SSH 키는 archive에 넣지 않았고 전송 전후 SHA256이 일치했다. 이 경로는 Git clone이 아니라 스냅샷이므로 이후 갱신은 새 릴리스 전달이나 정식 Git 배포로 진행한다.

EC2에서 초기 검증 이미지와 정식 master `d82cd01` API 이미지 빌드를 완료했다. 네트워크를 끈 임시 컨테이너의 설정·경로 검사 10개가 통과했다. 현재 서비스용 웹·DB는 별도 `industry-radar-deploy` 프로젝트에서 실행하며 DB 포트는 공개하지 않는다.

기업 121개·공시 587건·출처 블록 109,677개를 포함한 공개 레코드 110,520개를 새 DB에 복원했다. 모델별 건수와 원문 587개 SHA256이 원본과 일치했다. 계정·게시물·회원 분석/저장 보고서는 0건이며 검토자 계정 참조는 제외했다. 일부 분석/사례는 미승인 상태도 있으므로 이 숫자를 전체 승인 수로 해석하지 않는다. 원래 검토 상태는 유지했다.

대용량 JSON 전체 검사는 1GB 서버에서 swap을 많이 사용해 중단했고, Django JSONL 스트리밍으로 바꿨다. 줄 단위 복원 프로세스의 관측 메모리는 약 53MiB였다. 비공개 모델 제외·기존 파일 보존·압축 JSONL 왕복 검사 3개와 프론트 기존 검사 5개가 통과했다.

운영 비밀값은 EC2의 새 `shared/production.env`에 600 권한으로 생성했다. master 릴리스 파일을 유지하면서 `shared/compose.runtime.yml`로 공시 원문을 읽기 전용 연결했다. 실행 명령에는 기본 Compose·AWS override와 이 runtime override를 함께 전달한다. 새 배포 버전에서는 `compose.aws.yml`의 `PUBLIC_RAW_DIR` 설정을 사용해 같은 연결을 재현할 수 있다.

Let's Encrypt 인증서는 2027-03-21까지 유효하며 certbot timer와 Nginx reload hook을 등록했다. 개인 이메일을 CA 등록에 제공하지 않았다. 실제 HTTPS `/healthz`, 공개 회사 121개 조회, 비회원 session-status의 쿠키 미생성, Nginx·Compose healthcheck를 확인했다. 운영 `check --deploy`는 기존 HSTS 권장 경고 2개만 남는다.

Vercel 고정 주소에서 홈·JS·기업 비교·저장 보고서·로그인/가입·정책·동의 관리의 직접 접속이 200이다. `/api/` 프록시의 끝 슬래시를 별도 rewrite로 보존해 Django 주소가 404로 빠지는 문제를 수정했다. 없는 API·자산은 404를 유지한다. 실제 기업 121개 조회와 상세/보고서 응답, no-store, Secure CSRF 쿠키, 허용 프론트 Origin의 인증 단계 진입(잘못된 계정 401)과 다른 Origin 차단(403)을 확인했다. 실제 계정 생성이나 유료 AI 호출은 대신 수행하지 않았다.

공식 자료: [AWS 플랜과 크레딧](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html), [Vercel rewrites](https://vercel.com/docs/routing/rewrites), [Vercel 프록시 제한](https://vercel.com/docs/limits#proxied-request-timeout), [Vercel GitLab 연결](https://vercel.com/docs/git/vercel-for-gitlab), [Vite 설정](https://vercel.com/docs/frameworks/frontend/vite).
