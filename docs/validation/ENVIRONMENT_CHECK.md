> 이 폴더는 과거 실제 검증·오류·자료 분석 기록이다. 아래 날짜의 사실과 미실행 범위를 보존한다. 현재 실행·협업은 [START_HERE](../../START_HERE.md), 현재 제출물은 [outputs](../../outputs/README.md)가 기준이다. 과거 경로·수량·팀원 미정 문구를 오늘의 상태로 해석하지 않는다.

# 초기 환경 검증 기록

2026-12-07, 현재 Windows PC 기준. 팀원 PC와 실제 API 호출은 별도 검증 대상이다.

| 항목 | 실제 결과 |
|---|---|
| Python | 사용자 요청에 따라 3.12 설치, 가상환경 3.12.10 |
| Django / DRF | 5.2.20 / 3.16.1 |
| Node / npm | 24.18.0 / 11.16.0 |
| Vite | 기존 lock 파일의 6.4.6 |
| Docker / Compose | 29.10.1 / v5.8.1 |
| PostgreSQL / pgvector | 16.16 / 0.8.7 |
| DB | Compose healthcheck 통과, localhost:5432 바인딩 |
| 저장소 | named volume `industry-radar_postgres_data` |
| pip check | 의존성 충돌 없음 |
| 설정 단위 테스트 | 3개 통과; 필수값 누락, DEBUG 변환, PostgreSQL 설정 검증 |
| Django check | 문제 없음 |
| migrate | auth/contenttypes 및 vector 확장 적용 완료 |
| makemigrations --check --dry-run | 모델 변경 없음 |
| SQL | 서버·확장 버전 조회 및 실제 vector 거리 연산 성공 |
| npm ci / build | 기존 lock 유지, 설치와 빌드 성공 |
| HTTP | Django와 Vite 응답 및 `/api` 개발 프록시가 Django HTML을 전달하는 것 확인 |

환경 설정을 강화하고 psycopg/pgvector를 추가했다. 기존 의존성에 있던 Chroma, 로컬 임베딩, LangChain 및 분석 패키지는 현재 코드에서 사용하지 않으므로 초기 설치 목록에서 제외했다. 기능 구현 시 필요한 패키지만 추가한다. 기존 `GMS_KEY` 이름을 유지한다.

처음 npm 설치는 샌드박스의 사용자 캐시 권한 때문에 실패했고 권한을 확보한 재실행에서 성공했다. Python 3.12 설치도 샌드박스 pip가 지연되어 캐시를 사용하지 않는 권한 확보 실행으로 완료했다. 기존 Python 3.13 가상환경은 데이터 삭제 없이 `backend/.venv-python313`으로 옮겨 Git에서 제외했으며 실제 실행은 `backend/.venv`(3.12)를 사용한다.

HTTP 검증 중 초기 기대 상태코드와 실제 Django 초기 화면 동작이 달라 assertion 실패가 있었다. URL 설정이 비어 있고 DEBUG=True이면 초기 화면이 반환되는 실제 동작에 맞춰 검증을 수정했다. 이것은 서비스 API 구현 성공을 의미하지 않는다.

비밀값은 출력하지 않았고 기존 DART 키는 유지했다. 로컬 DB 암호와 Django 키는 무작위 생성해 `.env`에만 추가했다. README.md, 기존 DB와 기존 마이그레이션은 삭제·수정하지 않았다. 검증용 Django/Vue 서버는 종료하고 DB 컨테이너는 실행 상태로 유지한다. OpenDART/GMS 호출, 서비스 기능 테스트, 팀원 PC 재현은 미실행이다. commit/push는 하지 않았다.

## 후속 검증과 4차 문서 상태

위 표와 ‘API 미실행’ 문구는 **초기 환경 구성 당시의 기록**이다. 이후 단계의 결과를 덮어쓰지 않고 다음처럼 연결한다.

| 단계 | 실제 기록 | 범위 |
|---|---|---|
| 2차 OpenDART | [DART_VALIDATION.md](DART_VALIDATION.md) | 4종 31회, 15/15 보고서, 원문/사례 파일 |
| 3차 AI/RAG | [AI_VALIDATION.md](AI_VALIDATION.md), [RAG_VALIDATION.md](RAG_VALIDATION.md) | gpt-6-luna/임베딩 1536·임시 SQL, 구조화 13/15 기계 통과, 개선 인용 23/23 |
| 4차 최종 설계 | [ARCHITECTURE.md](../ARCHITECTURE.md) 및 연결 문서 | 설계·설치/실행 문서만 작성, 설치/서비스/DB 변경 없음 |

현재 실제 코드에서 업무 models.py/URLs는 비어 있다. session middleware/admin UI, Router/Pinia/Axios, pytest는 아직 구현/설치되지 않았다. 설치 안내의 최종 환경 기동은 서비스 기능 완료와 다르다. 새 PC에서는 받은 기존 migrate와 최소 연결부터 확인하며 아직 없는 load_demo/수집 명령은 실행하지 않는다.

3차의 실제 성공 요청은 `/v1/responses`와 `/v1/embeddings`였다. 팀 .env의 표준 BASE URL은 `/v1`로 문서화했지만 현재 검증 adapter는 suffix에 따라 transport를 고른다. SETUP.md의 최소 probe는 프로세스에서만 Responses 경로를 사용해 복원하며 .env를 바꾸지 않는다. GMS 상세 발급·계정 한도는 공식 계정 안내 확인이 남았다.

팀원 PC의 Windows/BIOS/WSL/새 설치·clone·DB·API/전체 서비스는 여전히 미검증이다. 원격의 현재 최신 브랜치는 fetch하지 않았고 로컬 develop도 아직 없다. 가이드 공유와 기준선 생성은 승인 후 담당자가 진행한다. 이번에는 commit/push·환경 설치·DB SQL·서비스 테스트를 재실행하지 않았다.
