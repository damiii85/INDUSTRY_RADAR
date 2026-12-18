# 기업 분석·AI 추천 3D 로딩

2026-12-18. 기존 API 계약과 결과 UI를 유지하며 첨부 이미지를 실제 Vue 화면에 적용했다.
참고 디자인: [LottieFiles 토스 사례](https://lottiefiles.com/kr/case-studies/toss).
Lottie 등 런타임 의존성을 추가하지 않았다. README·START_HERE와 기존 미커밋 작업 기록은 보존했다.

## 구성과 변경 파일

- `frontend/src/components/AnalysisLoading.vue`: 재사용 로딩 UI. 이미지·문구를 함께 250ms 전환하며
  전체 이미지에 작은 부유·탐색·회전·성장·바운스 모션을 적용한다.
  동일한 이미지/텍스트 영역으로 전환 중 높이를 유지한다. 카드·테두리·그림자 없이 기존 배경을 사용한다.
- `frontend/src/components/analysisLoadingSteps.js`: 이미지·문구·각 1500ms 장면 설정과 이미지 사전 디코딩.
  부모 분석·추천 패널이 마운트되면 다섯 이미지를 미리 읽는다. 사전 로딩 실패가 API 실행을 막지 않는다.
- `frontend/src/utils/minimumDisplay.js`: `ANALYSIS_DISPLAY_MS = 7500` 및 성공 결과의 최소 표시 대기.
  로딩 컴포넌트의 `minimumDuration` 기본값도 이 상수를 사용한다.
- `MemberAnalysisPanel.vue`, `CompanyRecommendations.vue`: 명시적 POST 실행과 새 로딩을 연결한다.
  성공 응답과 최소 대기가 모두 끝나면 기존 결과를 표시한다. 기존 동의·입력 해시·한도 처리는 유지한다.
- `frontend/tests/analysis-loading/`: 실제 컴포넌트용 격리 API, 미리보기 빌드, 브라우저 검사,
  공통 최소 대기 함수 테스트. 테스트 응답은 프로덕션 코드에 포함되지 않는다.

공시 질문은 같은 컴포넌트의 `compact` 모드를 사용한다. 마지막 AI 로봇 이미지만 표시하고
‘공시에서 답의 근거를 찾고 있어요’로 안내한다. 장면 전환 타이머와 7.5초 최소 대기는 적용하지 않는다.
응답을 받으면 바로 결과를 표시하며, 검색 범위 변경·로그아웃·화면 해제 시 요청을 취소한다.
기존 ‘RAG 초기 기능’ 배지는 제거했다.

## 이미지

원본은 `docs/design/assets/analysis-loading-original.png`에 바이트 그대로 보존했다(1536×1024, RGBA).
브라우저 Canvas로 정해진 영역을 분리하고 원본 알파를 유지했다. 새 그림을 생성하거나 배경을 덧입히지 않았다.
분리 후 불투명 영역의 중심을 맞추고 긴 변을 420px로 비율 유지 확대/축소하여 512×512 투명 캔버스에 배치했다.
WebP 품질 0.88, 총 253,106바이트. 원본은 프런트엔드 번들에서 참조하지 않는다.

저장 위치: `frontend/src/assets/analysis-loading/`

| 파일 | 원본 분리 영역 (좌, 상, 우, 하) | 바이트 | 안내 시간 |
| --- | --- | ---: | --- |
| step-01-report.webp | 60, 100, 475, 510 | 49,736 | 0–1.5초 |
| step-02-analysis.webp | 540, 100, 975, 510 | 51,394 | 1.5–3초 |
| step-03-radar.webp | 1015, 100, 1435, 515 | 51,242 | 3–4.5초 |
| step-04-transition.webp | 195, 530, 745, 910 | 48,388 | 4.5–6초 |
| step-05-ai.webp | 795, 515, 1230, 925 | 52,346 | 6초 이후 |

단계별 문구는 사용자 요청 그대로 설정했다. 실제 백엔드 단계가 아닌 분석 과정 소개이며
진행률·완료율·단계 완료 체크를 표시하지 않는다. 7.5초 이후에는 마지막 로봇 장면을 유지한다.

## API와 수명 관리

`POST /api/benchmark/me/analysis/`, `POST /api/benchmark/me/recommendations/`는 클릭 즉시 시작한다.
빠른 성공은 클릭 기준 7.5초까지 남은 시간만 기다린다. 느린 응답에는 7.5초를 다시 더하지 않는다.
추천은 기존대로 GET으로 한도·상태를 갱신한 후 결과를 표시한다.
HTTP 오류나 분석 실패 상태는 최소 시간을 기다리지 않고 기존 오류 UI로 전환한다.
정상 정보 보완 응답에는 최소 표시 시간이 적용된다. 기존 결과 GET 조회는 지연하지 않는다.

중복 클릭은 기존 실행 가드와 비활성화 버튼으로 차단한다.
화면 해제·로그아웃·프로필/기업 변경은 `AbortController`로 전송을 취소하고,
세대/순번 검증으로 오래된 응답을 버리며, 최소 대기 타이머도 취소한다.
브라우저 요청 취소가 서버에서 이미 실행한 AI 작업의 취소를 보장하지는 않는다.
장면 타이머는 마지막 장면에서 종료하며, 화면 해제 시 타이머와 visibility 이벤트를 정리한다.
탭 복귀 시 실제 경과 시간에 맞춰 장면을 갱신한다.

`prefers-reduced-motion`에서는 모션·페이드를 끄되 안내 시간과 요청 수명은 유지한다.
‘움직임 멈추기’는 이미지·인디케이터의 움직임과 전환 효과를 멈춘다. 요청과 결과 대기를 멈추지는 않는다.
스크린리더에는 단일 대기 상태를 알리고, 장면마다 반복 알림을 보내지 않는다.

## 검증 재현

저장소 루트에서 실행한다.

```text
npm.cmd --prefix frontend run build
node --test frontend/tests/analysis-loading/minimumDisplay.test.mjs
node --test frontend/tests/reportParagraphs.test.mjs
node frontend/tests/analysis-loading/build.mjs
python frontend/tests/analysis-loading/check_browser.py
```

브라우저 검사는 검증 환경에 이미 준비된 Playwright와 Windows Edge를 사용한다.
서비스 의존성이나 Python requirements에는 추가하지 않았다. 일반 Python 환경의 Playwright 또는
로컬 `data/processed/quality-tools`에서 가져오며, Edge 경로는 검사 파일에 명시되어 있다.
실제 서버 로그인·유료 AI 요청 없이 모의 API 응답으로 실제 컴포넌트를 실행한다.

미리보기: `data/processed/analysis-loading/preview.html`.
주소 끝에 `?standalone`을 붙이면 다섯 장면만 확인할 수 있다.
브라우저 결과 JSON과 화면 캡처는 같은 Git 제외 폴더에 저장한다.

## 실제 검증 결과

- Vue 프로덕션 빌드 통과. 최소 대기 함수 Node 테스트 4개 통과.
- 실제 Vue 컴포넌트의 Edge 브라우저 검사 24개 통과. 페이지 JavaScript 오류 0건.
- 분석·추천 각각 API 응답 1초, 5초, 7.5초, 15.5초 검사 통과.
  빠른 응답의 결과 확인은 7.53–7.98초, 15.5초 응답은 15.96–15.98초였다.
  브라우저 조작·DOM 관찰 지연을 포함하며, 추가 7.5초 대기는 발생하지 않았다.
- 오류 즉시 표시, 연속 클릭 시 POST 1회, 요청 중/최소 대기 중 화면 해제·로그아웃,
  프로필/기업 변경 시 타이머 0개·이전 결과 미표시를 확인했다.
- 1365/390/320px에서 다섯 장면 모두 가로 넘침이 없고 로딩 높이가 일정했다.
  전환 후 이미지가 디코딩되었고, 정지 버튼·동작 줄이기를 확인했다.
- 다섯 WebP가 모두 512×512이며 실제 투명 픽셀을 포함한다. 서비스 배경 위에서
  다른 오브젝트가 섞이지 않는지 육안 확인했다. 원본 파일의 SHA-256이 첨부본과 동일하다.
- 기존 API의 실제 서버 인증·유료 AI 흐름은 실행하지 않았다. 외부 AI 호출 0회.

코드·이미지·검증 기록은 `feature/company-detail-clarity`의 커밋·푸시 범위다.
원격 develop 반영은 별도 리뷰·병합 단계다.

후속 RAG 검사: `python frontend/tests/analysis-loading/check_browser.py --rag-only` 통과.
1초 응답의 추가 대기 없음, 8.3초 응답의 로봇 장면 유지, 실패 즉시 표시, 화면 해제 시 요청 취소,
배지 제거와 중복 POST 방지, 1365/390/320px 및 동작 줄이기를 검증했다.
