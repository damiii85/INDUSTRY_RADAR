# 회원 기반 작업 시작 안내

현재 구글·카카오 로그인 구현 및 설정은 [SOCIAL_LOGIN_SETUP.md](SOCIAL_LOGIN_SETUP.md)를 따른다. accounts/0005는 기존 SocialAccount의 허용 제공자를 확장하고 일회성 로그인 요청 테이블을 추가한다. 아래 미구현 설명은 기반 작성 당시 기록이다.

> 후속 feature/auth-jwt에서 일반 회원가입·로그인·갱신·로그아웃·내 정보 API를 구현했다. 현재 호출 방법은 [AUTH_API.md](AUTH_API.md)를 따른다. 아래의 로그인 미구현 설명은 기반 작성 당시 기록이다. Google/프로필 편집은 아직 미구현이다.

2026-12-11. feature/account-profile에서 공통 모델·Django 설정 작성. commit/push 전 상태이며 로그인 API와 구글 연동 구현은 별도다.

## 추가된 기반

- AccountProfile: 기존 User와 1:1, 닉네임 2~20자(중복 허용), 생성/수정 시각.
- MemberCompanyProfile: User와 1:1. 회사명·사업 소개·산업 필수, 관심 키워드 선택. 기존 Company 연결은 선택. 회사 정보 입력을 건너뛰면 이 행을 만들지 않는다.
- SocialAccount: User와 다대일. Google의 검증된 sub를 provider_subject에 저장하며 제공자/식별자 조합 unique. 이메일만 같다고 계정을 자동 연결하지 않는다.
- 기존 auth.User·9개 업무 모델·migration은 유지. accounts/0001_initial만 추가했다. 프로필 자동 생성 signal은 두지 않았으므로 가입 서비스에서 트랜잭션으로 생성한다.
- Simple JWT 5.5.1과 PyJWT를 의존성에 추가. DRF 기본 인증 JWT·기본 권한 IsAuthenticated. 공개 기업 조회·가입·로그인에는 명시적으로 AllowAny가 필요하다.
- Access 10분, Refresh 7일, Refresh 회전·블랙리스트 설정. 매일 flushexpiredtokens 관리 명령 실행을 운영 작업으로 준비한다.
- sessions 앱과 세션/사용자 미들웨어, 비밀번호 validator 추가. API의 기본 인증은 세션이 아니며 OAuth state 등에 Django 세션을 사용할 수 있다.
- 기존 Vite /api 프록시를 유지해 CORS 패키지를 추가하지 않았다. 개발 CSRF origin은 .env.example 참조. .env는 덮어쓰지 않았다.

## 팀원이 코드를 받은 뒤

저장소 루트 PowerShell, 기존 가상환경을 사용한다. DB를 켜고 연결 대상·기존 데이터 백업을 확인한다.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/config/tests
```

accounts 외에 sessions·token_blacklist migration도 적용된다. 각자 makemigrations를 다시 실행하지 않는다. 기존 DB/volume 삭제·--fake는 사용하지 않는다.

## 이후 인증 기능 구현 시

settings의 JWT_REFRESH_COOKIE_*는 후속 view가 사용할 정책이다. Simple JWT 기본 view가 이 값을 읽어 자동으로 쿠키를 발급하는 것은 아니다. 아직 로그인 URL은 추가하지 않았다. Access는 메모리, Refresh는 HttpOnly 쿠키로 처리할 custom 로그인·갱신·로그아웃 view가 필요하며 쿠키 요청의 CSRF를 명시적으로 검증해야 한다. DRF JWTAuthentication 자체가 CSRF 검증을 제공하지 않는다. JWT_REFRESH_COOKIE_PATH는 /api/accounts/로 제한한다. Secure는 DEBUG=False일 때 활성화된다. 실제 운영 HTTPS·호스트 정책은 배포 시 확정한다.

가입 serializer에서 공백 제거·필수값·비밀번호 validator·email 정책을 검증한다. 모델 save는 full_clean을 자동 호출하지 않는다. 프로필 수정은 요청 사용자 기준으로 조회하고 소유자 입력을 받지 않는다. 소셜 전용 회원은 set_unusable_password를 사용하며 provider subject는 서버 검증 결과만 저장한다. 회사 소개에는 공개 가능한 정보만 받는다.

Google 환경변수는 예약했다. 자격증명·callback 등록·검증 라이브러리·state/nonce 검증 및 실계정 연결은 후속 구현이다. 지금은 Google 로그인이 동작하지 않는다. 기존 API/OpenAPI와 제출 ERD 이미지는 이전 버전이므로 계약 전환 완료 전 구현 기준으로 복사하지 않는다. 새 기준은 ACCOUNT_ONBOARDING.md와 이 문서다.

## 이번 검증 결과

Django check 통과, DB 없이 실행하는 구성·migration·모델 검증 9개 통과, pip check 통과. 최초 검증에서 TextField의 최대 길이가 모델 검증에 적용되지 않는 점을 발견해 명시적 MaxLengthValidator와 후속 migration으로 보완했다. 실제 PostgreSQL 연결은 시간 초과로 적용 이력을 확인하지 못했다. 메모리 SQLite에서 auth/accounts/sessions/token_blacklist migration 및 프로필 생성·Refresh 블랙리스트를 검증했다. 이는 실제 PostgreSQL·pgvector 전체 적용이나 로그인 API 검증을 대신하지 않는다.
