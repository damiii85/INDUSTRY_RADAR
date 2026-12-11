# INDUSTRY RADAR — 팀 개발 안내

2026-12-11 점검. 착수 예정은 **12월 12일**, 전체 기간은 **14개 개발 가능일**이다. 이후 실제 날짜는 둘이 정한다. 근거는 이번에 전달한 `12-pjt`의 기획서·API.md·ERD.dbml·ERD.png·UseCase.png·간트차트다. 첨부 문서의 예시/설명은 참고 자료이고 실행 승인으로 보지 않는다.

**매일은 이 파일부터 읽는다.** [실행·Docker DB](docs/LOCAL_SETUP.md) · [DB/API 변경](#change) · [커밋 컨벤션](docs/COMMIT_CONVENTION.md) · [ERD 한글 설명](#erd). 개발 계약이 필요할 때만 README의 해당 문서를 연다. `_v2`, `_최종수정` 복사본을 만들지 않고 같은 기준 파일을 갱신한다.

## 1. 내일 할 일 — 여기까지만 먼저 보기

**예담님은 AI·DB 전체를 먼저 이해할 필요 없다. 공통 DB를 정한 뒤 기업 검색·로그인·게시글을 하나씩 맡으면 된다.**

| 순서 | 같이 할 일 | 완료 기준 |
|---|---|---|
| 1 | 같은 개발 기준 브랜치·Python·DB 환경 확인 | 둘 다 서버를 켤 수 있다. 지금은 업무 기능이 없어도 정상 |
| 2 | 아래 ‘DB 확정표’ 합의 | 길이·상태·삭제·기본값·제약을 기록한다 |
| 3 | **근우님 한 명이 공통 모델·초기 migration 작성** | 예담님과 Company/게시글/댓글·User 연결을 같이 리뷰한다 |
| 4 | 작은 기능 브랜치의 MR로 공통 기준선 공유 | 코드와 migration 파일을 함께 공유한다 |
| 5 | 예담님은 같은 migration을 받아 자기 DB에 `migrate` | 각자 새 migration을 만들지 않는다 |
| 6 | 기업 1개 + 보고서/게시글을 만들고 조회 확인 | 각자 같은 작은 데이터로 동작을 확인한다 |

내일 목표는 **DB 기준선 하나 + 각자 실행 + 작은 조회 하나**다. 600건 수집·추천·RAG 전체를 하루에 끝내려 하지 않는다. 기존 DB·migration·원문·.env는 보존한다. 기존 데이터가 있으면 변경 전 백업·복구 경로부터 확인한다.

### 예담님이 먼저 할 작은 작업

1. 로그인·가입 화면과 기업 검색 화면의 입력/출력만 확인한다.
2. DB 기준선 전에는 화면 틀·폼 검증·API 입력/응답 메모를 준비한다.
3. 기준선 후 **기업 목록 API 하나 → Vue에서 목록 표시 → 검색/빈 결과 → 페이지 이동**을 연결한다.
4. 그다음 세션 인증, 글 CRUD, 댓글 CRUD 순으로 진행한다. 서로 독립적인 작은 MR로 나눈다.

순서는 학습 부담을 줄이기 위한 착수안이다. 인증 구현은 로그인 UI와 별도로 서버 세션/CSRF까지 연결해야 끝난다. route guard만으로 작성자 권한을 처리하지 않는다.

## 2. 누가 무엇을 맡는가

| 담당 | 주 작업 | 상대가 도와줄 부분 |
|---|---|---|
| **고근우** | DB 공통 기준선, OpenDART 수집·정제, LLM 구조화, 임베딩, 추천·변화·RAG | 예담님이 원문·응답을 대조하고 API 사용성을 확인 |
| **박예담** | 인증, 기업 조회, 게시글·댓글 API, Vue 화면·UI/UX·RAG 인터페이스 | 근우님이 초기 모델·CSRF·권한·외부 오류를 리뷰 |
| 함께 | API 입력/응답 합의, 실제 화면 연결, 테스트, 발표 | 서로 만든 기능을 한 번씩 실행 |

**특히 `industry_radar`에는 근우님의 분석 모델과 예담님의 게시글/댓글 모델이 함께 있다. 모델/migration 변경은 동시에 하지 않는다.** 초기에는 근우님이 migration 생성을 맡고, 예담님은 모델 변경안을 먼저 공유한다. 기준선 이후 담당을 바꿀 때도 한 번에 한 사람만 생성한다.

### 개발 순서 한 줄씩

| 단계 | 근우님 | 예담님 |
|---|---|---|
| 공통 준비 | 모델·수집 시작점·작은 seed | 실행 환경·폼·API 계약 확인 |
| 기본 기능 | 작은 보고서 수집→파싱→구조화→검사 | 인증·기업 조회·게시글·댓글 |
| 분석 기능 | 벡터·과거 유사 기업→사업 변화→AI 후보 | 기업 상세·타임라인·후보·근거 화면 |
| 질의응답 | RAG 검색→생성→인용 검사 | 질문·답변·출처·오류 UI |
| 마무리 | AI·수량·비용 평가 | 사용자 흐름·권한·반응형·시연 |

데이터는 10→20→50→120개사로 확대한다. 120개 상장기업 × 2021~2025년 = 600건은 **목표**이고 실제 검증은 5개사·15건이다. 500개 인정 단위는 강사 확인 전이다. AI/RAG는 필수, 좋아요·관심기업·저장·스트리밍은 뒤로 미룬다.

## 3. DB 점검 결과 — 바로 migrate하기 전 확인

**결론: ERD의 큰 구조는 사용할 수 있지만, 내일 합의 없이 그대로 모델 생성할 상태는 아니다.**

| 이번에 실제 확인한 것 | 결과 |
|---|---|
| 첨부 DBML과 현재 저장소 `docs/ERD.dbml` | 줄바꿈 제외 내용 동일, 9개 업무 테이블 + 8개 Django 기본 테이블 |
| 첨부 API | 기존 25개 API를 요약한 문서. 세부 필드/상태는 별도 합의가 여전히 필요 |
| 첨부 기획서 | 고근우/박예담 역할 확인. 회원가입·세션·기업·추천·RAG·커뮤니티 범위 |
| 현재 업무 models.py·URL | 비어 있음. ERD가 이미 DB에 구현된 상태가 아님 |
| migration 파일 | `industry_radar/0001_enable_vector.py` 존재. 삭제하지 않음 |
| 디스크 migration 그래프 | 충돌 없음. 미래에 두 사람이 만든 migration까지 보장하는 것은 아님 |
| Django 시스템 검사 | 오류 없음. 업무 모델을 아직 검사한 결과는 아님 |
| DB 접속·실제 적용 이력 | 연결 실패로 미확인. 실제 테이블·vector 확장 버전·적용 이력은 내일 DB 실행 후 확인 |
| 세션 설정 | sessions 앱·SessionMiddleware·AuthenticationMiddleware 미등록. 로그인 전 추가 필요 |

### 내일 DB 확정표

아래는 **권장안**이다. 이번 점검에서 모델·DBML·DB를 변경하지 않았다. 둘이 결정한 내용을 기준 ERD와 모델에 먼저 반영한다.

| 항목 | 현재 빈틈 | 내일 결정할 권장 기준 |
|---|---|---|
| User | 기본 auth가 기존에 사용됨 | **기본 Django User·username 로그인 유지**, 새 User로 바꾸지 않음. FK는 `settings.AUTH_USER_MODEL` 참조 |
| 인증 | 세션 방향이나 설정 없음 | 세션+CSRF 사용 여부 확정, sessions 앱/미들웨어·암호 validator·CSRF 오류 처리 함께 구현 |
| 문자열 | 여러 `varchar`의 길이 미정 | 타입/길이/빈값 정책을 모델·API에 같이 고정. 코드/버전 64, 표시명 200, 경로/URL 2048을 출발안으로 검토하되 원문 표본으로 확인 |
| 검토 상태 | Snapshot만 전체 상태 명시 | Case/Observation도 pending/machine_valid/review_required/approved/rejected 공통 적용 여부 합의. **machine_valid는 사람 승인 아님** |
| 승인자 삭제 | reviewed_by의 on_delete 미정 | 감사 이력 보존을 위해 PROTECT 권고, 계정은 비활성화 우선. SET_NULL을 택하면 별도 감사 정보 보존 방식 합의 |
| 사례 승인 이력 | BusinessCase에는 review_status만 있고 승인자/시각 필드 없음 | reviewer/시각을 모델에 추가할지 검수 manifest에서 보존할지 합의. 현재 필드가 있다고 가정하지 않음 |
| 생성 기본값 | 여러 필수값 default 없음 | Report pending, 공개/활성 플래그·correction/withdrawn·빈 특징·처리 전 시각을 명시. Snapshot은 pending/is_active=false, 미완성 embedding=null 권고 |
| 임베딩 전 저장 | embedding은 null 허용, 메타데이터는 NOT NULL | 예정 모델/1536을 먼저 기록하고 input hash/시각은 생성 단계에 채울지, null/blank를 허용할지 결정 |
| JSON | DBML에는 object/array 구분만 | `default=dict`/`default=list` 같은 callable 사용, 구조·허용 키·source 참조 검증은 서비스에서 수행 |
| 부분 날짜 | 사건일이 JSON | `{value,precision}` 또는 null 유지. 월/년을 임의 실제 날짜로 바꾸지 않고 정렬용 구간만 계산 |
| 게시글/댓글 | 삭제는 비활성화 설계 | 작성자 PROTECT, 회사/부모 FK PROTECT, is_active=false 삭제. 부모 삭제 시 댓글 조회/변경은 404 |
| 공개 상태 집계 | analysis_status/available_years/latest_stage 규칙 미정 | 저장 필드를 무조건 추가하지 않고 서비스에서 계산. 연도별 추천 준비와 RAG 준비를 구분 |
| 관찰 응답 | 타임라인·사례 상세 DTO가 다름 | 같은 관찰의 공통 필드 또는 명시적 축약형으로 합의. DB를 바꿔 해결할 문제와 응답 계산을 구분 |

Post 제목 200자·본문 10000자, Comment 본문 2000자와 기본 User의 integer PK/업무 테이블 bigint PK는 기존 계약을 따른다. `varchar` 길이가 없다는 이유만으로 PostgreSQL/Django 5.2에서 문법 오류라고 단정하지 않는다. 이번에 정할 것은 서비스의 일관된 길이·입력 정책이다.

### 이미지에 선이 있다고 자동 보장되지 않는 제약

| 대상 | 반드시 반영할 것 |
|---|---|
| Company | corp_code unique, 숫자 8자리 문자열. 앞자리 0 유지 |
| Report | rcept_no unique. 같은 회사/연도/A001의 `is_current=true`는 최대 1개인 **조건부 UniqueConstraint** |
| SourceBlock | (report,parser_version,block_key) unique |
| Snapshot | (report,processing_key) unique + 보고서당 활성 approved 1개 조건부 unique |
| BusinessCase | (company,case_key) unique |
| Observation | (case,report,event_key) unique |
| DocumentChunk | (report,processing_key,chunk_index) unique. `(report,is_active)`를 unique로 만들면 여러 청크를 못 넣으므로 금지 |
| 교차 행·JSON | 사례/보고서의 회사 일치, supersedes 동일 논리 그룹·순환 금지, 근거 ID·해시·offset·quote, active chunk processing_key 1종은 서비스/트랜잭션 검증 |

FK 단일 인덱스와 unique 인덱스는 Django가 만드는 경우가 많다. 같은 것을 Meta.indexes에 중복 추가하지 않는다. 부분 날짜 JSONB 전체를 시간순 인덱스로 취급하지 않는다. PostgreSQL enum/HNSW를 이번 초기 기준선에 새로 도입할 필요는 없다.

## 4. migration 충돌 없이 일하는 방법

### 용어는 두 개만 기억하기

| 명령 | 의미 | 평소 누가 실행? |
|---|---|---|
| `makemigrations` | models.py 변경을 ‘DB 변경 설계 파일’로 만듦. DB 적용 아님 | **모델 변경 담당자 한 명** |
| `migrate` | 공유받은 변경 파일을 **내 DB**에 적용 | 변경을 받은 각자 |

**migration 파일은 Git으로 공유하고, DB와 비밀 .env는 각자 가진다.** 파일을 받았다고 실제 DB가 바뀌지는 않는다. `migrate`는 입력 데이터/임베딩을 채워주는 명령도 아니다.

### 공통 기준선 생성 순서 — 근우님, 모델 합의 후에만

1. 둘 다 같은 개발 기준 커밋에서 시작한다. 현재 이 작업 저장소는 `finalpjt`, 제출용 `12-pjt`는 별도 저장소다. **앱 코드와 manage.py가 있는 저장소를 개발 기준으로 합의한다.**
2. 예담님과 Company·Post·Comment·User FK를 먼저 검토하고 근우님이 초기 업무 모델을 한 번에 만든다.
3. vector 기존 migration 다음에 분석 모델이 의존하고, Company가 먼저 생성되도록 Django dependency를 확인한다. User FK는 swappable dependency를 사용한다. 파일 번호는 실제 생성된 것을 따르며 재번호하지 않는다.
4. 아래 생성·검사 후 기존 데이터가 없는 별도 테스트 DB와 각자의 개발 DB에서 적용을 확인한다. 첫 적용 전에 기존 데이터 백업/복구 경로 확인.
5. 모델+새 migration+관련 계약을 같은 MR로 공유한다. DBML SQL export로 테이블을 먼저 수동 생성하지 않는다.

저장소 루트 PowerShell, **DB 확정·모델 작성 후 실행할 명령**:

```powershell
# 모델 변경 담당자만 생성
.\backend\.venv\Scripts\python.exe backend/manage.py makemigrations companies industry_radar
.\backend\.venv\Scripts\python.exe backend/manage.py check
.\backend\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
# 새 파일의 SQL은 sqlmigrate <앱> <실제 생성 migration 이름>으로 별도 검토

# 계획·백업·적용 대상 DB를 확인한 뒤 각자 적용
.\backend\.venv\Scripts\python.exe backend/manage.py migrate
.\backend\.venv\Scripts\python.exe backend/manage.py showmigrations
.\backend\.venv\Scripts\python.exe backend/manage.py migrate --plan
```

예담님은 리뷰된 migration이 병합된 브랜치를 받아, **생성 명령 없이** `migrate --plan` → `migrate` → `showmigrations`를 실행한다. 그 뒤 기업·글·댓글 FK 저장과 잘못된 FK/중복/권한을 확인한다. 초기 공통 모델이 없는 지금 `makemigrations --check`가 통과해도 ERD 구현 완료가 아니다.

### 충돌이 났을 때

- 아직 공유하지 않은 같은 앱의 변경: 상대 기준선을 먼저 반영하고 담당자가 차이를 정리한다. 서로의 migration을 무작정 덮어쓰지 않는다.
- 같은 앱의 두 migration이 같은 부모에서 갈라짐: 두 변경 의미와 실제 적용 이력을 먼저 확인한다. 독립 변경이면 검토 후 merge migration을 만들 수 있지만 **`makemigrations --merge`가 필드 의미 충돌까지 해결하지는 않는다.**
- 이미 적용했거나 공유한 파일: 기존 migration 삭제/수정·번호 변경·`--fake`·DB/volume 삭제로 맞추지 않는다. 후속 migration으로 정리한다.
- `InconsistentMigrationHistory`, 이미 있는 테이블, FK/unique 실패: 즉시 적용을 멈추고 `showmigrations`, 적용 계획, 양쪽 파일/커밋을 확인한다. 데이터 보존 후 원인을 해결한다.

매일 작업 전에는 자신의 변경을 확인하고 기준 브랜치의 새 코드/migration을 받는다. 모델을 바꾸려면 먼저 “어느 앱의 어떤 필드를 변경할지” 공유한다. 특히 industry_radar 모델은 차례로 수정한다.

<a id="change"></a>

## DB/API를 바꿔야 할 때

**필요한 변경은 한다. 먼저 원하는 응답 예시 하나를 합의하고, 영향받는 코드·문서를 같은 MR에서 바꾼다.** 현재의 ERD/API는 출발 계약이지 수정 금지가 아니다.

### 평소 처리 순서

1. 변경 제안: “화면에서 어떤 값이 왜 필요한지, 현재/희망 JSON, 기존 데이터 영향”을 상대에게 공유한다.
2. 분류: 계산해서 내보낼 값인지, 실제 저장할 값인지, 아직 수집되지 않은 값인지 확인한다.
3. 합의: 필드 이름·자료형·필수/선택·null·정렬·페이지·권한·오류를 정한다. 모르는 매출 등을 AI로 만들어 채우지 않는다.
4. 수정: ERD/DBML·모델·migration(필요한 경우), serializer/service/view·API/OpenAPI·Vue·seed를 영향 범위에 맞게 함께 고친다.
5. 검증: 이전 데이터·빈값·없는 자료·권한·기존 화면까지 확인하고 변경 이유/실제 결과를 MR에 쓴다.
6. 공유: 리뷰·병합 후 상대가 코드와 migration을 받는다. 필요할 때 자기 DB에 migrate하고 seed 버전도 맞춘다.

| 변경 예 | DB migration? | 실제 고칠 곳 |
|---|---|---|
| 기업명은 FK에 있는데 응답에 company_name이 필요 | 대개 불필요 | serializer/조회 최적화·API/OAS·Vue. 같은 이름 컬럼을 중복 저장하지 않음 |
| 글 제목 길이·새 저장 필드·unique·FK·새 테이블 | 필요 | ERD/DBML·models·새 migration·API·Vue·관련 데이터 |
| 결과 이름만 바꾸기, 정렬/페이지/기본값/필수 요청 변경 | 모델 변경 없으면 불필요 | API/OAS·serializer/service·호출 화면·계약 테스트 |
| 미확인 날짜/매출 요청 | 우선 자료 확인 | 출처 없으면 null/unknown. DB·응답 필드 추가만으로 실제 값이 생기지 않음 |
| 임베딩 모델·차원 변경 | 차원 등 저장 구조가 바뀌면 필요 | 처리 버전·모델/차원·입력 해시·재임베딩·검색 호환성. 기존 벡터와 혼합 금지 |
| 공시 정정·원문 변경 | 구조가 같으면 대개 불필요 | 새 원문/처리 버전·사례/벡터 재생성·출처 상태 |

예: 예담님이 “게시글 카드에 기업명이 필요하다”고 하면 `company_id`로 Company.name을 연결해 응답하는 안부터 검토한다. 회사명 컬럼을 Post에 새로 추가하는 것부터 시작하지 않는다. serializer가 새 값을 계산할 수 있어도 추가 DB 조회가 글마다 반복되지 않는지 확인한다.

### 기존 데이터가 있는 DB를 바꾸는 방법

- **새 NOT NULL 필드**: 기존 행을 무엇으로 채울지 먼저 정한다. 임의 값이 부적절하면 nullable/안전한 기본값으로 추가 → 근거 있는 값 채우기 → 데이터 확인 → 필요 시 NOT NULL 강화한다.
- **필드 rename**: 값 보존 목적이면 RenameField로 생성됐는지 확인한다. 삭제+새 필드 추가로 나와 기존 값이 사라지지 않는지 SQL을 검토한다.
- **unique/자료형/길이 축소/FK 제약**: 기존 중복·범위·길이·참조를 먼저 조회·정리한다. 충돌 데이터를 지우거나 --fake로 통과시키지 않는다.
- **필드 삭제**: 화면/API/수집/분석에서 더 이상 쓰지 않는지 확인하고 데이터 보존 필요를 검토한 뒤 별도 migration으로 제거한다.
- 코드만 이전 commit으로 되돌려도 DB는 자동 복구되지 않는다. 역 migration은 데이터 손실 가능성을 확인한 경우에만 검토한다. 기본 대응은 원인 파악 후 후속 수정 migration이다.

2인 내부 개발에서는 같은 MR로 API와 Vue를 맞춘다. 다른 브랜치/시연본도 당장 써야 하면 기존 필드를 잠깐 유지하고 새 필드를 추가한 뒤 호출부를 바꾸는 식으로 순서를 나눈다. 작은 필드 변경마다 새 프레임워크나 `/api/v2/`를 만들 필요는 없다.

[DB 변경 전 백업 방법](docs/LOCAL_SETUP.md#db-변경-전-백업)은 실행 안내에서 확인한다.

### 변경 제안·MR에 이 네 줄만 적기

```text
문제: 어느 화면/처리에서 무엇이 부족한가
변경: 이전 JSON/DB → 원하는 JSON/DB
영향: 모델·migration·API·Vue·seed 중 바뀌는 곳
검증: 실제 실행 결과 / 미실행 / 기존 데이터 처리 방법
```

<a id="git"></a>

## 커밋과 MR 규칙

커밋 형식·type별 예시·브랜치·MR 절차는 [커밋 컨벤션](docs/COMMIT_CONVENTION.md)을 확인한다.

<a id="run"></a>

## 개발 환경 실행

Docker DB 시작·종료, 로컬 PostgreSQL 대안, 최초 환경 준비, Django·Vue 실행은 [개발 환경 실행 안내](docs/LOCAL_SETUP.md)를 확인한다.

<a id="erd"></a>

## 5. ERD를 한국어로 이해하기

**DB는 PostgreSQL 하나이고, 아래 이름들은 그 안의 테이블이다. pgvector는 별도 DB가 아니라 벡터를 저장/검색하는 확장이다.**

| 테이블 | 쉬운 뜻 | 왜 필요한가 |
|---|---|---|
| Company | 기업 명부 | 기업 검색과 모든 분석의 출발점 |
| BusinessReport | 접수번호별 사업보고서 | 연도·정정 버전·원문 출처 관리 |
| SourceBlock | 원문의 문단·표 | AI가 인용한 문장이 실제 있는지 검증 |
| CompanySnapshot | 특정 보고서에서 뽑은 사업·제품 특징 | 기업끼리 의미 유사도 비교 |
| BusinessCase | 기업의 하나의 확장 사업군 | ‘열관리 진출’ 같은 사례를 연도에 걸쳐 묶기 |
| CaseObservation | 그 사례를 각 보고서에서 관찰한 사건·단계 | 계획→개발→공급 등의 변화를 근거와 연결 |
| DocumentChunk | RAG가 검색할 원문 조각 | 질문에 맞는 근거 검색 |
| InsightPost | 기업과 연결할 수 있는 사용자 글 | 커뮤니티 의견 공유 |
| InsightComment | 글에 달린 댓글 | 의견 교환 |
| User·Group·Permission·Session 등 | Django 기본 회원/권한/로그인 정보 | 직접 다시 만들지 않고 Django 사용 |

관계는 `기업 1 → 여러 보고서 → 여러 원문 블록/스냅샷/검색 청크`, `기업 1 → 여러 사례 → 여러 관찰`, `관찰 → 근거 보고서`다. `사용자 1 → 여러 글/댓글`, `글 1 → 여러 댓글`, `기업 1 → 여러 글(연결 선택)`도 있다.

예를 들어 ‘2023년 열관리 계획, 2025년 양산’이면 회사는 Company 1개, 연도별 보고서는 2개, 열관리 BusinessCase는 1개, 각 보고서 관찰은 CaseObservation 여러 개다. 같은 사례가 두 해에 나왔다고 신사업 2개로 세지 않는다. Snapshot 벡터는 기업 비교용, Chunk 벡터는 질문 검색용이라 서로 바꿔 쓰지 않는다.

### 표 읽는 법

`PK`=행의 고유번호, `FK`=다른 표 연결, `unique`=중복 금지, `NN/NOT NULL`=DB의 NULL 금지, `NULL`=미확인/미입력. `blank`=입력 검증의 빈값 허용이며 NULL과 다르다. `JSONB`=구조화된 데이터, `timestamptz`=시간대 있는 시각(UTC 저장/KST 표시), `vector(1536)`=1536개 숫자의 의미 벡터다. 모델 FK를 `company`로 선언하면 DB에 `company_id`가 생기므로 `company_id=ForeignKey(...)`로 중복 접미사를 만들지 않는다.

아래는 **첨부 DBML의 모든 테이블·필드** 설명이다. 처음에는 접어 두고 필요한 표만 열어본다. `길이 미정`, `삭제 정책 미정` 표시는 실제 남은 결정이며 완료로 간주하지 않는다.

<details>
<summary>영문 상태 코드의 한글 뜻</summary>

| 구분 | 코드 → 한글 |
|---|---|
| 보고서 처리 analysis_state | pending=대기, processing=처리 중, ready=준비됨, failed=실패 |
| 검수 review_status | pending=대기, machine_valid=기계 검사 통과, review_required=사람 검토 필요, approved=사람 승인, rejected=거절. Case/Observation의 전체 집합은 내일 합의 |
| 원문 review_state | ready=사용 가능한 정상 블록, quarantined=문제 있어 격리한 블록 |
| 사업 stage | planned=계획, research=연구, development=개발, commercialized=사업화, production_supply=양산·공급, revenue_generating=매출 발생, expanding=확장, withdrawn=철수, unknown=확인 불가 |
| 변화 change_kind | new=신규, progress=진행, expansion=확장, withdrawal=철수, restatement=정정·재서술 |
| 사건 날짜 precision | day=일까지 확인, month=월까지만 확인, year=연도만 확인. 날짜 전체 null은 불명 |
| 공시 filed_at_precision | date=공시일만 확인, datetime=시각까지 확인, unknown=정밀도 확인 불가 |
| 근거 주체 subject | issuer=보고 기업 본사, subsidiary=자회사, group=그룹, unknown=미확인. 상세 공개 코드 집합은 API에서 합의 |
| 수주·양산·매출 bool | true=명시 근거로 확인, false=명시적 부정, null=확인 못 함. 미확인을 false로 저장하지 않음 |

단계는 항상 순서대로 올라가지 않는다. 계획일이 지났다고 실제 양산·매출로 변경하지 않는다. 여러 제품 중 하나의 매출을 사업군 전체·본사 전체의 성과로 확대하지 않는다.

</details>

<details>
<summary>기업 명부 Company — 12개 필드</summary>

테이블: `companies_company`

기업을 식별하는 기준 표. 이름이 같거나 바뀌어도 corp_code로 구분한다. 앱: companies.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 기업 PK | PK · NULL 불가 |
| `corp_code` | `varchar(8)` | OpenDART 기업코드. 선행 0 보존, 숫자 8자리 검증 | 중복 금지 · NULL 불가 |
| `name` | `varchar(200)` | 기업 표시명, icontains 검색 | NULL 불가 |
| `stock_code` | `varchar(6)` | 종목코드, blank 허용. 비상장에 NULL을 임의 적용하지 않음 | NULL 불가 |
| `industry_code` | `varchar(16)` | 원문 업종코드, blank 허용. 자리수 정규화 금지 | NULL 불가 |
| `industry_category` | `varchar(40)` | 팀 주 분류, blank 허용 | NULL 불가 |
| `industry_tags` | `jsonb` | 보조 태그 array, default [] | NULL 불가 |
| `industry_classification_version` | `varchar(40)` | 분류 버전, blank 허용 | NULL 불가 |
| `profile` | `jsonb` | 현재 개황 object: 영문명/대표자/주소/결산월. 과거 특징으로 사용 금지 | NULL 불가 |
| `profile_fetched_at` | `timestamptz` | 현재 개황 수집 시점 | NULL 허용 |
| `dart_modified_on` | `date` | DART 원장 수정일 | NULL 허용 |
| `is_supported` | `boolean` | 분석 지원 여부. 검색 가능 여부와 구분 | NULL 불가 · 기본값 false |

</details>

<details>
<summary>사업보고서 버전 BusinessReport — 20개 필드</summary>

테이블: `industry_radar_businessreport`

행 하나는 접수번호 하나의 문서 버전이다. 같은 회사/연도도 정정 전후 여러 행이 될 수 있다. 앱: industry_radar.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 공시 버전 PK | PK · NULL 불가 |
| `company_id` | `bigint` | 제출 기업 FK, Django PROTECT | NULL 불가 · FK → companies_company.id |
| `fiscal_year` | `smallint` | 사업연도 PositiveSmallInteger, 0~32767. 접수연도와 구분 | NULL 불가 |
| `period_end` | `date` | 결산일 | NULL 불가 |
| `report_type` | `varchar` | MVP A001 사업보고서. 최대 길이 미정 | NULL 불가 |
| `rcept_no` | `varchar(14)` | 버전별 접수번호, 숫자 14자리 문자열 | 중복 금지 · NULL 불가 |
| `filed_at` | `timestamptz` | 공개 시점. 일자만 알면 KST 당일 시작. 출처 정밀도는 filed_at_precision | NULL 불가 |
| `filed_at_precision` | `varchar(16)` | date/datetime/unknown. 출처 기반, 자정으로 추측 금지 | NULL 불가 |
| `report_name` | `varchar` | 원문 제목. 최대 길이 미정 | NULL 불가 |
| `is_correction` | `boolean` | 정정 공시 여부 | NULL 불가 |
| `supersedes_id` | `bigint` | 확인된 이전 공시 버전 self FK, Django PROTECT | NULL 허용 · FK → industry_radar_businessreport.id |
| `is_current` | `boolean` | 현재 활성 공시. 논리 그룹별 최대 1개(조건부 UNIQUE 주석 참조) | NULL 불가 |
| `is_withdrawn` | `boolean` | 철회 여부 | NULL 불가 |
| `raw_path` | `varchar` | data/raw 아래 ZIP 상대 경로. 절대 경로 응답 금지. 길이 미정 | NULL 불가 |
| `raw_sha256` | `varchar(64)` | ZIP 원본 SHA-256 | NULL 불가 |
| `source_url` | `varchar` | 비밀키 없는 공시 URL. URLField 최대 길이 미정 | NULL 불가 |
| `active_parser_version` | `varchar` | 승인해 사용하는 블록 세트 버전. 길이 미정 | NULL 허용 |
| `analysis_state` | `varchar` | pending / processing / ready / failed. 저장 길이 미정 | NULL 불가 |
| `error_code` | `varchar` | 노출 가능한 안전한 오류 코드. 길이 미정 | NULL 허용 |
| `processed_at` | `timestamptz` | 분석 처리 시점 | NULL 허용 |

</details>

<details>
<summary>원문 블록 SourceBlock — 12개 필드</summary>

테이블: `industry_radar_sourceblock`

보고서 안의 문단·표를 원문 인용의 기준으로 보관한다. 검색 편의를 위해 가공해도 이 text는 바꾸지 않는다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 근거 블록 PK, evidence API의 id | PK · NULL 불가 |
| `report_id` | `bigint` | 원문 보고서 FK, Django PROTECT | NULL 불가 · FK → industry_radar_businessreport.id |
| `parser_version` | `varchar` | 파싱/정제 규칙 버전. 길이 미정 | NULL 불가 |
| `block_key` | `varchar` | 동일 보고서/파서 내 블록 식별 키. 길이 미정 | NULL 불가 |
| `order` | `integer` | 문서 내부 순서 | NULL 불가 |
| `section_path` | `jsonb` | 절 제목 경로 string array | NULL 불가 |
| `kind` | `varchar` | paragraph / table. 저장 길이 미정 | NULL 불가 |
| `text` | `text` | 불변 표준 텍스트. 인용 offset은 Unicode code point의 반개구간 | NULL 불가 |
| `text_sha256` | `varchar(64)` | 표준 텍스트 SHA-256 | NULL 불가 |
| `table_data` | `jsonb` | rows/rowspan/colspan/headers/unit/notes/related_block_ids | NULL 허용 |
| `source_locator` | `jsonb` | XML 멤버명/line/XPath/정제 및 보정 내역 | NULL 불가 |
| `review_state` | `varchar` | ready / quarantined. 파싱 손상 격리. 길이 미정 | NULL 불가 |

</details>

<details>
<summary>기업 사업 특징 CompanySnapshot — 19개 필드</summary>

테이블: `industry_radar_companysnapshot`

보고서 한 버전에서 추출·검수한 사업/제품 특징이다. processing_key별 재처리 버전이 가능하고 추천용 벡터를 가진다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 스냅샷 버전 PK | PK · NULL 불가 |
| `report_id` | `bigint` | 보고서 FK, Django PROTECT. 기업/연도는 보고서에서 파생 | NULL 불가 · FK → industry_radar_businessreport.id |
| `processing_key` | `varchar(64)` | 원문/파서/프롬프트/스키마/LLM fingerprint | NULL 불가 |
| `facts` | `jsonb` | 사업/제품/서비스/기술/R&D 및 인용 | NULL 불가 |
| `validation` | `jsonb` | 기계 검사/거절 사유/작은 review_history 배열 | NULL 불가 |
| `feature_text` | `text` | 승인된 추천용 정제 텍스트 | NULL 불가 |
| `feature_parts` | `jsonb` | 항목별 문구 및 원문 참조 | NULL 불가 |
| `llm_model` | `varchar` | 추출 모델 provenance. 길이 미정 | NULL 불가 |
| `prompt_version` | `varchar` | 추출 프롬프트 버전. 길이 미정 | NULL 불가 |
| `schema_version` | `varchar` | 구조화 스키마 버전. 길이 미정 | NULL 불가 |
| `review_status` | `varchar` | pending / machine_valid / review_required / approved / rejected. 길이 미정 | NULL 불가 |
| `reviewed_by_id` | `integer` | Django 기본 User 승인자 FK. on_delete 미정 | NULL 허용 · FK → auth_user.id |
| `reviewed_at` | `timestamptz` | 의미 검토 시점 | NULL 허용 |
| `is_active` | `boolean` | 보고서 내 현재 추천 입력 버전. active 승인본 최대 하나 | NULL 불가 |
| `embedding` | `vector(1536)` | 기업 유사도용 벡터. 실패 시 승인 사실 유지하고 NULL | NULL 허용 |
| `embedding_model` | `varchar` | text-embedding-3-small. 길이 미정 | NULL 불가 |
| `embedding_dimensions` | `integer` | 1536 강제 검증 | NULL 불가 |
| `embedding_input_hash` | `varchar(64)` | 임베딩 입력 해시, 재임베딩 판단 | NULL 불가 |
| `embedded_at` | `timestamptz` | 임베딩 완료 시점 | NULL 허용 |

</details>

<details>
<summary>사업 확장 사례 BusinessCase — 12개 필드</summary>

테이블: `industry_radar_businesscase`

열관리·제조물류 로봇 같은 사업군을 여러 해에 걸쳐 한 사례로 묶는다. 아래 관찰 표와 연결한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 사업군 사례 PK | PK · NULL 불가 |
| `company_id` | `bigint` | 사례 기업 FK, Django PROTECT | NULL 불가 · FK → companies_company.id |
| `case_key` | `varchar(120)` | 검토한 안정 키. 제목/LLM 출력 그대로 사용 금지 | NULL 불가 |
| `title` | `varchar` | 사례 제목. 길이 미정 | NULL 불가 |
| `existing_business` | `text` | 기존 사업/역량 | NULL 불가 |
| `expansion_business` | `text` | 확장 사업 분야 | NULL 불가 |
| `canonical_tags` | `jsonb` | 정규 제품/시장 태그 | NULL 불가 |
| `subject` | `jsonb` | 실제 주체: 본사/자회사/그룹, 명칭/corp_code(내부 값 nullable) | NULL 불가 |
| `first_event_date` | `jsonb` | 최초 확인 사건 부분 날짜 {value,precision}. 불명은 전체 NULL | NULL 허용 |
| `first_observed_fiscal_year` | `integer` | 표본 최초 관찰 사업연도. 실제 진입연도 아님 | NULL 허용 |
| `review_status` | `varchar` | approved만 후보 사용. 전체 상태 집합/길이 미정 | NULL 불가 |
| `is_active` | `boolean` | 사례 활성 여부 | NULL 불가 |

</details>

<details>
<summary>사례의 연도별 관찰 CaseObservation — 18개 필드</summary>

테이블: `industry_radar_caseobservation`

특정 보고서가 그 사례를 어떤 단계·주체·날짜로 설명했는지 보관한다. 같은 사례의 반복 관찰과 실제 새 사건을 구분한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 관찰 PK | PK · NULL 불가 |
| `case_id` | `bigint` | 사례 FK, Django PROTECT | NULL 불가 · FK → industry_radar_businesscase.id |
| `report_id` | `bigint` | 근거 공시 FK, Django PROTECT. 사례와 회사 일치 검증 | NULL 불가 · FK → industry_radar_businessreport.id |
| `event_key` | `varchar` | 사건 정규 키. 길이 미정 | NULL 불가 |
| `product_label` | `varchar` | 하위 제품명. 길이 미정 | NULL 불가 |
| `change_kind` | `varchar` | new / progress / expansion / withdrawal / restatement. 길이 미정 | NULL 불가 |
| `stage` | `varchar` | planned / research / development / commercialized / production_supply / revenue_generating / expanding / withdrawn / unknown. 길이 미정 | NULL 불가 |
| `event_date` | `jsonb` | 실제 사건 부분 날짜 {value,precision:day/month/year} | NULL 허용 |
| `planned_production_date` | `jsonb` | 미래 양산 계획 부분 날짜. 실제 사건일과 구분 | NULL 허용 |
| `order_received` | `boolean` | 수주 확인. 불명 NULL, 명시적 부정만 false | NULL 허용 |
| `production_confirmed` | `boolean` | 양산 명시 근거 확인. 불명 NULL | NULL 허용 |
| `revenue_confirmed` | `boolean` | 해당 제품 매출 명시 근거 확인. 불명 NULL | NULL 허용 |
| `summary` | `text` | 관찰 주장 요약 | NULL 불가 |
| `evidence` | `jsonb` | source_block_id/hash/start/end/quote/claim_key의 array. SQL FK 아님 | NULL 불가 |
| `validation` | `jsonb` | 검사/검토 이력, pending_proposal/history/출처 processing_key | NULL 불가 |
| `review_status` | `varchar` | 의미 승인 상태. 전체 상태 집합/길이 미정 | NULL 불가 |
| `reviewed_by_id` | `integer` | Django 기본 User 검토자 FK. on_delete 미정 | NULL 허용 · FK → auth_user.id |
| `reviewed_at` | `timestamptz` | 의미 검토 시점 | NULL 허용 |

</details>

<details>
<summary>RAG 검색 조각 DocumentChunk — 15개 필드</summary>

테이블: `industry_radar_documentchunk`

원문 블록에서 만든 질문 검색 단위. 검색용 text와 인용 기준 source_spans를 분리한다. Snapshot 벡터와 목적이 다르다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | BigAutoField 검색 청크 PK | PK · NULL 불가 |
| `report_id` | `bigint` | 보고서 FK, Django PROTECT | NULL 불가 · FK → industry_radar_businessreport.id |
| `parser_version` | `varchar` | 부모 블록 파서 버전. 길이 미정 | NULL 불가 |
| `chunking_version` | `varchar` | 청킹 규칙 버전. 길이 미정 | NULL 불가 |
| `chunk_index` | `integer` | 버전 세트 내 청크 순서 | NULL 불가 |
| `processing_key` | `varchar(64)` | 입력/파서/청킹/임베딩 모델 fingerprint | NULL 불가 |
| `text` | `text` | 검색용 텍스트, 긴 표 헤더/단위 반복 보존 | NULL 불가 |
| `source_spans` | `jsonb` | 부모 블록 ID 및 offset array. SQL FK 아님 | NULL 불가 |
| `section_path` | `jsonb` | 절 경로 array | NULL 불가 |
| `embedding` | `vector(1536)` | RAG 검색용 벡터. 기업 유사도 벡터와 용도 구분 | NULL 허용 |
| `embedding_model` | `varchar` | text-embedding-3-small. 길이 미정 | NULL 불가 |
| `embedding_dimensions` | `integer` | 1536 강제 검증 | NULL 불가 |
| `input_sha256` | `varchar(64)` | 입력 해시, 재실행 판단 | NULL 불가 |
| `is_active` | `boolean` | 현재 검색 세트 활성 여부. 보고서별 active processing_key 하나 | NULL 불가 |
| `created_at` | `timestamptz` | 청크 생성 시점 UTC | NULL 불가 |

</details>

<details>
<summary>커뮤니티 게시글 InsightPost — 8개 필드</summary>

테이블: `industry_radar_insightpost`

회원이 쓴 의견이며 검증된 공시 사실과 다르다. 한 기업에 선택적으로 연결할 수 있다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | 이 행을 식별하는 자동 증가 고유번호 | PK · NULL 불가 |
| `author_id` | `integer` | 기본 User, Django PROTECT, 서버 지정 | NULL 불가 · FK → auth_user.id |
| `company_id` | `bigint` | 선택 기업 FK, Django PROTECT | NULL 허용 · FK → companies_company.id |
| `title` | `varchar(200)` | trim 1~200 | NULL 불가 |
| `body` | `text` | trim 1~10000, plain text | NULL 불가 |
| `created_at` | `timestamptz` | 행이 처음 생성된 시각 | NULL 불가 |
| `updated_at` | `timestamptz` | 행이 마지막 수정된 시각 | NULL 불가 |
| `is_active` | `boolean` | 공개/활성 여부. false면 논리 삭제 상태로 취급 | NULL 불가 · 기본값 true |

</details>

<details>
<summary>게시글 댓글 InsightComment — 7개 필드</summary>

테이블: `industry_radar_insightcomment`

한 게시글에 달린 회원 의견. 부모 게시글이 비활성화되면 댓글도 조회·수정하지 못하게 한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `bigint` | 이 행을 식별하는 자동 증가 고유번호 | PK · NULL 불가 |
| `post_id` | `bigint` | Post FK, Django PROTECT | NULL 불가 · FK → industry_radar_insightpost.id |
| `author_id` | `integer` | User FK, Django PROTECT | NULL 불가 · FK → auth_user.id |
| `body` | `text` | trim 1~2000, plain text | NULL 불가 |
| `created_at` | `timestamptz` | 행이 처음 생성된 시각 | NULL 불가 |
| `updated_at` | `timestamptz` | 행이 마지막 수정된 시각 | NULL 불가 |
| `is_active` | `boolean` | 공개/활성 여부. false면 논리 삭제 상태로 취급 | NULL 불가 · 기본값 true |

</details>

<details>
<summary>회원 User — 11개 필드</summary>

테이블: `auth_user`

Django 기본 회원 표. 직접 복제하지 않고 기본 auth 모델을 사용한다. accounts 앱은 이를 이용하는 인증 기능을 만든다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | Django 기본 User의 AutoField, 도메인 bigint와 구분 | PK · NULL 불가 |
| `password` | `varchar(128)` | Django 비밀번호 해시. 원문 금지 | NULL 불가 |
| `last_login` | `timestamptz` | 마지막 로그인 시점 | NULL 허용 |
| `is_superuser` | `boolean` | 모든 권한 보유 여부 | NULL 불가 · 기본값 false |
| `username` | `varchar(150)` | 기본 로그인 식별자, Django validator 적용 | 중복 금지 · NULL 불가 |
| `first_name` | `varchar(150)` | 기본 User 필드, blank 허용 | NULL 불가 |
| `last_name` | `varchar(150)` | 기본 User 필드, blank 허용 | NULL 불가 |
| `email` | `varchar(254)` | 선택 입력(blank), UNIQUE 아님. 이메일 로그인 없음 | NULL 불가 |
| `is_staff` | `boolean` | 관리 사이트 접근 자격 | NULL 불가 · 기본값 false |
| `is_active` | `boolean` | 사용자 활성 여부 | NULL 불가 · 기본값 true |
| `date_joined` | `timestamptz` | 가입 시점. Django timezone.now 기본값 | NULL 불가 |

</details>

<details>
<summary>권한 그룹 Group — 2개 필드</summary>

테이블: `auth_group`

운영자 등 권한 묶음을 관리하는 Django 기본 표. 일반 회원용 별도 Profile 표는 현재 설계에 없다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | 기본 그룹 PK AutoField | PK · NULL 불가 |
| `name` | `varchar(150)` | 권한 그룹 이름 | 중복 금지 · NULL 불가 |

</details>

<details>
<summary>모델 종류 ContentType — 3개 필드</summary>

테이블: `django_content_type`

어느 Django 앱의 어느 모델인지를 식별한다. 기본 권한이 어떤 모델에 대한 것인지 연결할 때 사용한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | 기본 ContentType PK AutoField | PK · NULL 불가 |
| `app_label` | `varchar(100)` | Django 앱 라벨 | NULL 불가 |
| `model` | `varchar(100)` | Django 모델 이름 | NULL 불가 |

</details>

<details>
<summary>개별 권한 Permission — 4개 필드</summary>

테이블: `auth_permission`

모델별 추가/조회/수정/삭제 같은 권한을 나타낸다. 이 표만으로 게시글 작성자 여부까지 자동 검사되지는 않는다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | 기본 권한 PK AutoField | PK · NULL 불가 |
| `name` | `varchar(255)` | 권한 표시명 | NULL 불가 |
| `content_type_id` | `integer` | 대상 모델 FK, Django CASCADE | NULL 불가 · FK → django_content_type.id |
| `codename` | `varchar(100)` | 권한 코드 | NULL 불가 |

</details>

<details>
<summary>회원↔그룹 연결 — 3개 필드</summary>

테이블: `auth_user_groups`

한 회원이 여러 그룹에 속하고 한 그룹에 여러 회원이 속하는 다대다 연결 표. Django가 자동 관리한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | 기본 auth 자동 중간 테이블 PK AutoField | PK · NULL 불가 |
| `user_id` | `integer` | User FK, Django CASCADE | NULL 불가 · FK → auth_user.id |
| `group_id` | `integer` | Group FK, Django CASCADE | NULL 불가 · FK → auth_group.id |

</details>

<details>
<summary>회원↔개별 권한 연결 — 3개 필드</summary>

테이블: `auth_user_user_permissions`

그룹을 거치지 않고 특정 회원에게 직접 준 권한의 다대다 연결 표. Django가 자동 관리한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | 기본 auth 자동 중간 테이블 PK AutoField | PK · NULL 불가 |
| `user_id` | `integer` | User FK, Django CASCADE | NULL 불가 · FK → auth_user.id |
| `permission_id` | `integer` | Permission FK, Django CASCADE | NULL 불가 · FK → auth_permission.id |

</details>

<details>
<summary>그룹↔권한 연결 — 3개 필드</summary>

테이블: `auth_group_permissions`

그룹에 어떤 권한들이 있는지 저장하는 다대다 연결 표. Django가 자동 관리한다.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `id` | `integer` | 기본 auth 자동 중간 테이블 PK AutoField | PK · NULL 불가 |
| `group_id` | `integer` | Group FK, Django CASCADE | NULL 불가 · FK → auth_group.id |
| `permission_id` | `integer` | Permission FK, Django CASCADE | NULL 불가 · FK → auth_permission.id |

</details>

<details>
<summary>로그인 세션 Session — 3개 필드</summary>

테이블: `django_session`

세션 인증 사용 시 Django가 관리한다. 브라우저 쿠키의 세션 키로 서버의 로그인 상태를 찾는다. 현재 settings에 sessions 추가 필요.

| 필드 | DB 타입 | 한글 설명 | 연결·빈값·제약 |
|---|---|---|---|
| `session_key` | `varchar(40)` | Django 세션 키 | PK · NULL 불가 |
| `session_data` | `text` | 인코딩/서명된 세션 내용. User FK 컬럼은 없음 | NULL 불가 |
| `expire_date` | `timestamptz` | 세션 만료 시점 | NULL 불가 |

</details>

<details>
<summary>ERD에는 생략된 Django migration 이력 표</summary>

`django_migrations`는 앱의 업무 모델이 아니라 Django가 관리하는 적용 이력이다. 직접 models.py에 만들거나 행을 수정하지 않는다. 이번에는 DB 연결 실패로 실제 존재/내용을 확인하지 못했다.

| 필드 | 뜻 |
|---|---|
| id | 이력 고유번호 |
| app | 적용한 앱 이름 |
| name | 적용한 migration 이름 |
| applied | 적용 시각 |

</details>


## 6. 다른 문서를 다시 볼 때와 주의할 차이

- 오늘의 한 장 안내는 이 파일이다. API를 구현할 때만 제출 API.md의 해당 번호와 [상세 계약](docs/API.md)을 확인한다. UI는 첨부 화면설계를 따른다.
- 최신 제출 기획서의 고근우·박예담 역할을 안내·계획·간트에 반영했다. 일상 실행은 [개발 환경 실행 안내](docs/LOCAL_SETUP.md), Git은 [커밋 컨벤션](docs/COMMIT_CONVENTION.md), 기능·스토리·추적은 REQUIREMENTS, AI 관련 계약은 AI.md로 통합했다. 이전 중복본은 제거하고 Git 이력으로 확인한다.
- 제공 간트의 D11/E11·F11 등에서 빈값 비교·기간 수식의 잘못된 따옴표를 발견했다. **외부 12-pjt 원본은 그대로 두고, 저장소 outputs의 현재 간트는 수식·14개 개발일 입력표·17개 세부 작업으로 보완했다.** 실제 날짜는 아직 비워 두며 Excel에서 최종 재계산·인쇄를 확인해야 한다.
- 이전 제출 WBS의 ‘추천·RAG’ 같은 큰 묶음은 검색/후보/생성/인용 검사로 분해했다. 현재 [세부 WBS](docs/WBS.csv)와 간트는 같은 작업 목록을 쓴다.
- 첨부 Use Case의 ‘가입·로그인·로그아웃’은 한 타원으로 묶여 있으나 로그아웃은 로그인 사용자 기능으로 구현한다. 운영자 권한이 일반 글 API에서 타인 글 수정 권한을 자동 허용한다는 뜻은 아니다.
- 이 정리는 문서·제출물과 문서 검증 도구의 정리다. 서비스 코드·DB·migration·외부 첨부 원본·Git commit/push는 변경/실행하지 않았다. 실제 DB 연결/이력 검증과 필드 정책 합의는 내일 남아 있다.

공식 참고: [Django migration](https://docs.djangoproject.com/en/5.2/topics/migrations/) · [필드/NULL/blank/CharField](https://docs.djangoproject.com/en/5.2/ref/models/fields/) · [기본 User와 중도 교체 주의](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/#changing-to-a-custom-user-model-mid-project). 설치한 Django 5.2 기준으로 확인했다.
