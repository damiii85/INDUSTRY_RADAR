# 기능별 실제 실행 화면

2026년 12월 23일 로컬 개발 서버의 실제 구현과 수집 데이터로 촬영했습니다. API 응답을 가짜 결과로 교체하지 않았습니다.

## 파일 목록

| 기능 | README용 GIF | 발표용 MP4 | 제출용 PNG |
|---|---|---|---|
| 기업 검색·업종 탐색 | [GIF](01-discovery.gif) | [MP4](01-discovery.mp4) | [PNG](01-discovery.png) |
| 기업 상세·재무·매출 구조 | [GIF](02-detail.gif) | [MP4](02-detail.mp4) | [PNG](02-detail.png) |
| 회원가입·필수 동의 | [GIF](08-signup-consent.gif) | [MP4](08-signup-consent.mp4) | [PNG](08-signup-consent.png) |
| 로그인·닉네임·기업 등록 | [GIF](03-account.gif) | [MP4](03-account.mp4) | [PNG](03-account.png) |
| 두 기업 비교·AI 전략 추천 | [GIF](04-comparison-ai.gif) | [MP4](04-comparison-ai.mp4) | [PNG](04-comparison-ai.png) |
| 두 기업 RAG·공시 출처 | [GIF](05-rag.gif) | [MP4](05-rag.mp4) | [PNG](05-rag.png) |
| 커뮤니티·댓글·좋아요·스크랩 | [GIF](06-community.gif) | [MP4](06-community.mp4) | [PNG](06-community.png) |
| 저장 보고서 재조회 | [GIF](07-saved-report.gif) | [MP4](07-saved-report.mp4) | [PNG](07-saved-report.png) |

## 촬영·편집 기준

- 원본: 1280×820 실제 Edge 브라우저 녹화
- GIF: 가로 1,100px, 초당 8프레임 기준, 반복 재생
- MP4: H.264, 음성 없음, 발표 자료 삽입용
- PNG: 실제 기능 화면 캡처, 일부는 결과 영역 전체 캡처
- 긴 대기 구간은 배속 편집하고 마지막 화면은 잠시 유지했습니다. 실제 처리 속도를 측정한 영상은 아닙니다.
- 비교·RAG는 매그나칩반도체와 SK하이닉스의 공개 공시를 사용했습니다. 반복 질문은 정상적인 완료 답변 캐시를 재사용했습니다.
- 매출 구조는 승인된 자료가 있는 삼성전자 2024·2023년 화면을 사용했습니다.
- 회원·게시글·댓글은 로컬 시연용 데이터입니다. 비밀번호·토큰·실제 회원 개인정보는 공개 파일에 포함하지 않았습니다.
- 파일별 재생 길이·크기·해시는 [manifest.json](manifest.json)에 기록했습니다.

README 제출 시 `demo/` 폴더를 함께 보관하면 상대경로 이미지와 영상 링크를 유지할 수 있습니다. 발표에는 GIF보다 MP4 삽입을 권장합니다.
