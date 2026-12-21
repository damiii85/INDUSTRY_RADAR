# JWT 인증 API: 프런트·커뮤니티 연결 기준

### 개인정보 동의 추가 (2026-12-21)

accounts/0006 적용 후 가입과 소셜 시작에 각각 명시적 약관·개인정보·필수 쿠키 동의 및 최신 문서 버전/해시가 필요하다. 기존 회원은 로그인 user의 requires_consent를 확인한다. 동의가 없으면 회원 API는 403 consent_required다. 공개 정책/쿠키 안내, 본인 동의 내역·철회와 입력 계약은 [PRIVACY_CONSENT.md](PRIVACY_CONSENT.md)를 따른다. 회원가입 동의가 AI 실행 시 외부 전송 동의를 대체하지 않는다.

### 구글·카카오 로그인 추가 (2026-12-21)

소셜 로그인 시작/콜백/회원 생성과 기존 JWT 복구를 연결했다. accounts/0005 migration이 필요하다. 앱 생성, `.env`, Redirect URI, API 계약, 계정 분리 정책과 실제 테스트 절차는 [소셜 로그인 설정](SOCIAL_LOGIN_SETUP.md)을 따른다. 아래의 Google 미구현 설명은 이전 단계의 기록이다. 현재 외부 앱 키 등록과 실계정 로그인 확인은 별도 완료 조건이다.

### 닉네임 1회 변경 정책 추가

user 응답에 can_change_nickname을 추가한다. 자동 생성 이후 최초 닉네임 변경만 허용하고 nickname_changed_at에 시각을 기록한다. 재변경은 409 nickname_change_locked다. 현재와 동일한 닉네임은 400이며 변경 기회를 소비하지 않는다. 화면은 변경 확인·완료 dialog를 제공한다. accounts/0003 migration 적용이 필요하며 기존 닉네임 변경 기록은 없으므로 적용 이전 회원의 과거 변경을 소급 판정하지 않는다. 산업 목록은 서버 12개 선택지와 같은 기본 목록을 화면에도 두어 일시 조회 실패 시 빈 드롭다운을 방지한다. 회사 정보 조회 오류는 별도로 안내한다.

## 마이페이지 API (feature/account-settings)

아래 API는 로그인한 본인 정보만 처리한다. 사용자 ID를 입력받지 않는다.

| Method / URL | 입력 | 성공 |
|---|---|---|
| PATCH /api/accounts/me/ | {nickname}, 2~20자 | 200 {user} |
| GET /api/accounts/me/company/ | 없음 | 200 {company_profile, industries} |
| PUT /api/accounts/me/company/ | company_name,industry,business_description,interests(선택) | 최초 201, 수정 200 {company_profile} |

미등록 company_profile은 null, industries는 {value,label} 배열이다. Bearer Access가 필요하다. 회사명 1~100자, 사업 소개 20~1000자, 관심 키워드 최대 200자, 산업은 반환된 선택지 코드를 사용한다. PUT은 전체 교체이며 관심 키워드 생략 시 빈 문자열이다. 공개 Company 원장과 독립된 사용자 입력으로 저장하고 직접 입력으로 전환할 때 기존 기업 링크를 해제한다. 오류는 기존 400/401/405 형식을 따른다. 닉네임 수정에 아이디·이메일 필드를 보내면 400이다.

마이페이지 화면에서 닉네임·회사 입력과 저장, 산업 선택, 로딩·실패·재시도·입력 보존을 연결했다. 비밀번호 변경·탈퇴는 이번 범위가 아니다. 통합 테스트 10개 및 Vue 빌드 통과. 실브라우저 저장·새로고침 확인은 미실행이며 신규 migration은 없다.

## Vue 연결 후속 (feature/auth-ui)

기존 AuthPage 디자인을 유지해 login_id·필수 이메일·자동 닉네임 API를 연결했다. 가입 성공 후 로그인, 로그인 성공 후 기업 검색으로 이동한다. 공통 auth.js는 Access를 메모리에만 두며 새 페이지 진입 시 CSRF 조회→Refresh→내 정보로 로그인 상태를 복구한다. Header의 로그인/로그아웃 상태와 MyPage의 기본 계정 표를 연결했다. 갱신은 한 페이지 내 중복 요청을 공유한다. 다중 탭의 동시 Refresh 경합은 별도 브라우저 검증 대상이다.

입력 오류·CSRF·요청 제한·네트워크 실패를 표시하고 제출 중 중복 입력을 막는다. 현재 프로필 수정·회사 정보·커뮤니티 인증 API 연결은 별도 작업이다. 실브라우저에서 가입→로그인→페이지 이동/새로고침→마이페이지→로그아웃을 최종 확인해야 한다.

2026-12-11 feature/auth-jwt 구현. 기존 API.md/openapi.yaml의 세션 기반 인증 5개 operation을 대체하는 현재 인증 계약이다. 비인증 업무 API는 기존 계약을 유지한다. 신규 migration은 없다. 회원 프로필 변경·회사 프로필 CRUD·Google 로그인·이메일 소유 검증은 이번 범위 밖이다.

## 요청 순서

1. GET /api/accounts/csrf/ → csrf_token을 메모리에 저장. 브라우저가 csrftoken 쿠키를 저장한다.
2. signup/login/refresh/logout POST에 X-CSRFToken 헤더를 보낸다. Vite 프록시 /api를 사용한다. 비밀번호·토큰을 URL이나 로그에 넣지 않는다.
3. 로그인 응답 access는 메모리에만 저장한다. 로그인으로 CSRF가 회전하므로 응답 csrf_token으로 교체한다.
4. 보호된 API에 Authorization: Bearer <access>를 붙인다. Refresh는 HttpOnly radar_refresh 쿠키이며 JSON에 노출하지 않는다.
5. 새로고침 시 csrf 조회 후 refresh로 Access를 복구한다. Access 만료 시 refresh는 한 번만 공유 실행하고 원래 요청을 한 번 재시도한다. 실패하면 로그인 상태를 비운다. 무한 재시도하지 않는다.
6. 로그아웃 성공 시 Access·사용자 상태를 지운다. 서버는 해당 Refresh를 폐기하고 쿠키를 지운다. 다른 기기의 로그인은 유지한다.

## 엔드포인트

| Method / URL | 입력 | 성공 | 인증 |
|---|---|---|---|
| GET /api/accounts/csrf/ | 없음 | 200 {csrf_token} | 공개 |
| POST /api/accounts/signup/ | login_id,password,password_confirm,email | 201 {user} | 공개+CSRF |
| POST /api/accounts/login/ | login_id,password | 200 {access,user,csrf_token} + Refresh 쿠키 | 공개+CSRF |
| POST /api/accounts/token/refresh/ | {} + Refresh 쿠키 | 200 {access} + 교체 Refresh 쿠키 | CSRF |
| POST /api/accounts/logout/ | {} + 선택적 Refresh 쿠키 | 204 본문 없음, 쿠키 삭제 | CSRF |
| GET /api/accounts/me/ | 없음 | 200 {user} | Bearer Access |

가입 예시:

```json
{"login_id":"radarmember1","password":"<사용자 입력>","password_confirm":"<같은 값>","email":"member@example.com"}
```

user 응답은 {id,login_id,email,nickname}이다. 기존 회원에 AccountProfile이 없으면 nickname은 null이다. 가입은 자동 로그인하지 않는다. 회사 입력은 가입 필수 조건이 아니다. 이메일은 형식을 검증하지만 소유를 인증하지 않았으며 중복도 허용한다. 로그인 식별자는 login_id이다. 닉네임도 중복 허용이다. 알 수 없는 입력 필드·빈 아이디·비밀번호 불일치·취약한 비밀번호·아이디 중복은 400이다. 사용자와 프로필 생성은 같은 transaction으로 처리하며 암호는 해시 저장한다.

신규 가입 아이디는 영문 소문자와 숫자만 허용하며 최대 150자다. 형식 오류와 중복은 각각 다른 문구를 `error.fields.login_id`로 전달한다. 기존 계정의 로그인 규칙은 그대로 적용한다.

## 오류와 보안

```json
{"error":{"code":"validation_error","message":"요청 값을 확인해 주세요.","fields":{"nickname":["이 필드는 최소 2 글자 이상이어야 합니다."]}}}
```

400 validation_error/parse_error(공통 코드는 validation_error), 401 authentication_required(자격 오류·만료·잘못된/폐기된 토큰), 403 csrf_failed/permission_denied, 405 method_not_allowed, 415 unsupported_media_type, 429 rate_limited. 401의 WWW-Authenticate는 Bearer다. 로그인 실패는 계정 없음·비밀번호 오류·비활성을 같은 안내로 처리한다. 로그인/가입/갱신은 IP별 합산 20회/분의 개발용 캐시 제한이다. 이는 단일 프로세스 개발용이며 운영 분산 제한이나 공격 방어를 보장하지 않는다.

Access 10분, Refresh 7일. Refresh 소비 시 이전 토큰을 블랙리스트에 넣고 새 토큰으로 교체한다. PostgreSQL 행 잠금으로 갱신 재사용을 직렬화한다. 로그아웃은 반복 호출해도 204이며 Refresh가 없어도 쿠키를 지운다. 이미 발급된 Access는 로그아웃 후에도 만료까지 유효할 수 있다. 기본 쿠키 Path=/api/accounts/, SameSite=Lax, HttpOnly, DEBUG=False일 때 Secure다. 변경된 브라우저 origin은 허용 origin/HTTPS 정책과 함께 검토한다.

## 팀원의 커뮤니티 연결

글/댓글 작성자는 request.user로 지정하고 body의 user_id를 신뢰하지 않는다. 조회는 명시적으로 AllowAny, 작성은 IsAuthenticated, 수정/삭제는 작성자 권한을 추가한다. 쿠키만 보낸다고 커뮤니티 API가 인증되지 않는다. 반드시 Authorization 헤더를 보낸다. 비밀번호·이메일은 커뮤니티 작성자 공개 응답에 포함하지 않는다.

## 검증

```powershell
.\backend\.venv\Scripts\python.exe backend/manage.py test accounts --settings=config.settings_auth_test --noinput
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/config/tests
.\backend\.venv\Scripts\python.exe backend/manage.py check
```

인증 통합 테스트 7개(해시/프로필·입력/중복·CSRF·로그인/조회/갱신재사용/로그아웃·비활성·토큰 만료/Method·요청 제한), 기존 검증 9개 통과. 인증 테스트는 별도 메모리 SQLite로 실행하며 실제 개발 DB에 연결하지 않는다. PostgreSQL 동시 갱신 잠금과 브라우저 쿠키 동작은 이번에 실행 검증하지 않았다. API 화면은 아직 없다.

참고: [Django CSRF](https://docs.djangoproject.com/en/5.2/ref/csrf/), [Simple JWT 토큰 정책](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/settings.html).

로그인 아이디의 외부 필드는 login_id로 통일한다. Django 내부 auth.User.username에 매핑하며 기존 사용자·DB·migration은 유지한다. 과거 username 요청은 400이다. 가입 요청에는 nickname을 받지 않고 서버가 탐색자_랜덤문자 형태로 생성한다. 기존 회원의 닉네임은 유지하며 닉네임 변경 API는 후속 구현이다.
