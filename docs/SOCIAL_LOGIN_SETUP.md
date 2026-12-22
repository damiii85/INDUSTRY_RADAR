# 구글·카카오 로그인 설정

개인정보 동의 후속: 소셜 회원가입 전에는 우리 서비스의 약관·개인정보·필수 쿠키 안내에 각각 동의한다. 기존 소셜 로그인은 `login_only=true`로 매번 체크하지 않는다. 신규 계정은 동의할 가입 화면으로 안내하고, 기존 회원은 동의 누락·변경이 있을 때 로그인 후 확인한다. accounts/0006 적용 및 [개인정보 동의 구현](PRIVACY_CONSENT.md)을 함께 확인한다. 이전에 로그인한 회원을 동의한 것으로 자동 처리하지 않는다.

2026-12-21. 소셜 로그인 API/UI는 구현했다. 카카오 실제 계정의 최초 로그인은 아래 기록과 같이 확인했다. Google은 실제 앱 키와 사용자 동의를 거친 확인이 남아 있다. 기존 일반 로그인·회원·공시 데이터는 유지한다. 추가 패키지는 없다.

현재 PC에는 accounts/0005를 적용했다. 소셜 관련 자동 테스트 15개, 전체 백엔드 305개 중 301개 통과/4개 건너뜀, Vue 프로덕션 빌드 및 Django 시스템 검사 통과.

### 실제 카카오 로그인 확인 (2026-12-21)

사용자가 직접 카카오 로그인·동의를 진행한 뒤 기업 검색 화면으로 복귀했다. DB에서 카카오 계정 1개, 활성 회원과 자동 프로필, 비밀번호 로그인 불가 상태, 일회성 callback 소비 및 유효한 서비스 Refresh 토큰 발급을 확인했다. 사용자가 새로고침 시 로그인 유지 및 로그아웃 후 같은 닉네임으로 재로그인을 확인했다. `.env` 변경 직후 서버가 이전 값을 읽고 있어 설정 재로드가 필요했으며, 재로드 후 `/social/providers/`에서 kakao=true를 확인했다. 개인정보·제공자 사용자 ID·토큰·키 값은 기록하지 않는다.

## 1. 공통 준비

로그인 버튼은 로컬 에셋의 Google G와 카카오 말풍선 심볼을 사용한다. Google PNG는 [공식 로그인 에셋](https://developers.google.com/static/identity/images/signin-assets.zip)의 Android+Web/PNG @2x/Light/Show text=No/Shape=Square 원본이며, 버튼 내부에서는 여백을 제외한 G를 표시한다. 카카오 SVG는 [공식 축약형 버튼](https://developers.kakao.com/tool/images/resource/preview/login-simple-ko.svg)의 심볼 경로를 사용한다. 이미지에는 빈 alt를 두고 버튼 텍스트로 접근 가능한 이름을 제공한다. [Google 브랜드 가이드](https://developers.google.com/identity/branding-guidelines), [카카오 디자인 가이드](https://developers.kakao.com/docs/ko/kakaologin/design-guide)를 참고한다.

로컬 접속은 `http://localhost:5173`으로 통일한다. Django 8000번 서버와 Vue 5173번 서버를 모두 실행한다. 브라우저는 Vite `/api` 프록시를 통해 로그인한다. `localhost`와 `127.0.0.1`을 섞으면 쿠키나 Redirect URI가 일치하지 않을 수 있다.

프로젝트 루트의 기존 `.env`에서 아래 변수만 추가/수정한다. 다른 설정을 덮어쓰지 않는다. 키는 채팅·스크린샷·Git에 공유하지 않는다.

```dotenv
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:5173/api/accounts/google/callback/
KAKAO_CLIENT_ID=
KAKAO_CLIENT_SECRET=
KAKAO_REDIRECT_URI=http://localhost:5173/api/accounts/kakao/callback/
```

DB 변경은 로그인 요청 일회성 검증 테이블 추가 및 기존 SocialAccount의 허용 제공자 확장이다. 기존 Google 계정 행은 유지된다. 팀원은 코드를 받은 후 기존 가상환경으로 아래 명령을 실행한다. 현재 PC의 가상환경은 `backend/venv`이며 다른 PC는 실제 경로를 사용한다.

```powershell
.\backend\venv\Scripts\python.exe backend/manage.py migrate
```

`.env` 변경 뒤 Django 서버를 재시작한다. 키/시크릿/Redirect URI가 모두 설정된 제공자 버튼이 활성화된다. 활성화는 설정 값의 존재를 뜻하며 키의 실제 유효성은 제공자 로그인 단계에서 확인된다.

## 2. 구글 앱 만들기

1. [Google Cloud Console](https://console.cloud.google.com/)에 로그인하고 프로젝트를 만들거나 선택한다.
2. Google Auth Platform에서 브랜딩/동의 화면을 설정한다. 앱 이름은 `INDUSTRY RADAR`, 지원 이메일과 개발자 연락처는 본인 이메일로 입력한다.
3. 외부 사용자용 연습 앱이라면 테스트 상태에서 본인·팀원 계정을 테스트 사용자로 등록한다. 조직용 계정의 관리 정책에 따라 허용 범위가 다를 수 있다.
4. 클라이언트에서 OAuth 클라이언트를 만들고 애플리케이션 유형을 **웹 애플리케이션**으로 선택한다. 콘솔에 따라 ‘API 및 서비스 → 사용자 인증 정보’에서 진입할 수도 있다.
5. 승인된 리디렉션 URI에 아래 주소를 정확히 등록한다. 이 구현은 서버 리디렉션 방식이므로 JavaScript SDK나 프론트 클라이언트 시크릿 설정은 필요 없다.

```text
http://localhost:5173/api/accounts/google/callback/
```

6. 발급된 클라이언트 ID와 클라이언트 보안 비밀번호를 `.env`의 `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`에 입력한다.
7. 서버 재시작 → 로그인 화면 → ‘Google로 계속하기’ → 본인 계정 동의 → 기업 검색 화면으로 돌아오는지 확인한다.

공식 안내: [웹 서버 OAuth](https://developers.google.com/identity/protocols/oauth2/web-server), [Google 로그인/OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect).

## 3. 카카오 앱 만들기

1. [Kakao Developers](https://developers.kakao.com/)에 로그인하고 앱을 만든다. 앱 이름·사업자/개인 개발자 정보 등 화면에서 요구하는 정보를 본인 기준으로 입력한다.
2. 앱의 **카카오 로그인 → 사용 설정**을 ON으로 설정한다.
3. **앱 → 플랫폼 키 → REST API 키**에서 REST API 키와 연결된 클라이언트 시크릿을 확인한다. `KAKAO_CLIENT_ID`에는 REST API 키를 넣는다. JavaScript 키·네이티브 키·Admin 키를 넣지 않는다.
4. REST API 키의 카카오 로그인 Redirect URI에 아래 주소를 정확히 등록한다. 콘솔 버전에 따라 카카오 로그인 설정에서 URI 등록 화면으로 이동할 수 있다.

```text
http://localhost:5173/api/accounts/kakao/callback/
```

5. `.env`의 `KAKAO_CLIENT_ID`, `KAKAO_CLIENT_SECRET`을 입력한다. 현재 구현은 두 값을 모두 요구한다. 카카오 REST API 키는 현재 클라이언트 시크릿 사용을 기본으로 한다.
6. 현재 로그인에는 카카오 사용자 ID만 필요하다. 이메일·프로필 사진·카카오톡 권한을 필수 요청하지 않는다. OpenID Connect 설정도 이 구현의 필수 조건은 아니다.
7. 서버 재시작 → ‘카카오로 계속하기’ → 동의 → 기업 검색 화면으로 돌아오는지 확인한다.

공식 안내: [카카오 로그인 설정](https://developers.kakao.com/docs/ko/kakaologin/prerequisite), [REST API](https://developers.kakao.com/docs/ko/kakaologin/rest-api).

## 4. 계정·토큰 처리

- 제공자와 사용자 식별자 조합으로 기존 소셜 계정을 찾는다. 처음이면 비밀번호 로그인이 불가능한 새 User와 자동 닉네임 프로필을 만든다.
- 이메일이 기존 회원과 같아도 자동 병합하지 않는다. Google/Kakao/아이디 로그인을 번갈아 쓰면 서로 다른 계정일 수 있다. 명시적인 계정 연결/해제 기능은 이번 구현 범위가 아니다.
- Google 사용자 ID는 서버가 토큰을 교환한 뒤 Google UserInfo에서 얻은 `sub`다. Google 이메일은 `email_verified=true`인 경우만 저장한다. 카카오는 서버 사용자 조회의 정수 `id`를 사용하고 이메일은 저장하지 않는다.
- 기존 Refresh HttpOnly 쿠키를 발급하고, 복귀 화면에서 기존 `/token/refresh/`와 `/me/`로 로그인 상태를 복구한다. 서비스 JWT와 제공자 액세스 토큰은 복귀 URL에 넣지 않는다. 제공자 액세스/리프레시 토큰은 DB에 보관하지 않는다.
- 시작 POST는 CSRF 검증을 한다. state는 브라우저의 서명된 HttpOnly 쿠키와 일치해야 하며 DB에서 10분 만료/일회성 소비를 검증한다. Google은 PKCE S256을 추가한다. 다른 브라우저·제공자·만료·중복 callback은 로그인되지 않는다.
- 로그아웃은 INDUSTRY RADAR 로그인만 종료한다. Google/Kakao 자체 계정의 로그인 상태나 서비스 연결을 해제하지 않는다.
- Django 개발 서버의 callback 요청 로그에서는 code/state 쿼리를 숨긴다. 배포 시 Nginx·로드밸런서·접근 로그에도 OAuth callback 쿼리를 기록하지 않도록 설정해야 한다.

## 5. API 계약

| 메서드 | 경로 | 입력 / 결과 |
|---|---|---|
| GET | `/api/accounts/social/providers/` | `{providers:{google:boolean,kakao:boolean}}`, 공개, 비밀값 없음 |
| POST | `/api/accounts/social/{provider}/start/` | CSRF 필수. 기존 회원은 `login_only: true`, 신규 가입은 [정책 동의 필드](PRIVACY_CONSENT.md#api)와 선택 `next`를 보냄. 인증 URL과 상태 쿠키를 반환 |
| GET | `/api/accounts/{provider}/callback/` | 제공자 code/state → 검증 후 Refresh 쿠키 및 내부 경로 302 |

`provider`는 google/kakao만 지원한다. `next`는 구현된 companies/mypage/insights 내부 화면만 허용한다. callback 실패는 `/login?social_error=failed`, 사용자 취소는 `social_error=cancelled`로 이동한다. 제공자 원문 오류·토큰을 노출하지 않는다. 모든 응답은 no-store다. 시작/콜백은 기존 인증 IP 제한을 공유한다.

## 6. 실제 시연 확인

각 제공자에서 최초 가입, 재로그인 시 같은 계정 유지, 새로고침 로그인 유지, 마이페이지 닉네임, 로그아웃, 사용자 동의 취소를 확인한다. 실제 데이터 저장은 로그인한 계정에 귀속되므로 기존 계정의 저장 보고서가 소셜 신규 계정에서 안 보이는 것은 계정 분리 정책에 따른 동작이다.

`redirect_uri_mismatch`/카카오 `KOE006`은 주소의 포트·호스트·마지막 `/`·해당 앱의 등록 여부를 확인한다. 카카오 `KOE004`는 로그인 사용 설정, `KOE010`은 클라이언트 시크릿과 해당 REST API 키의 연결을 확인한다. Google 접근 차단은 테스트 사용자와 조직 정책을 확인한다. 서버 오류를 공유할 때 code/state/토큰/시크릿은 제거한다.

배포 때는 두 제공자의 실제 HTTPS 도메인 callback을 콘솔에 추가하고 `.env`의 Redirect URI도 같은 주소로 바꾼다. 공개 이용 전 동의 화면·정책 문서·제공자별 공개 설정과 버튼 디자인 가이드를 점검한다. 현재는 로컬 연습 및 팀 테스트용이다.
