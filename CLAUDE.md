# CLAUDE.md — 금속제련기술사 학습 앱 (metal-pe-study)

## 무엇인가
금속제련기술사 제142회(2027-05-22 필기) 합격을 위한 개인 학습 앱. 기출 465문항(97~139회) 분석, 하루 3문항 커리큘럼,
문항별 답안 뼈대(안) → 모범답안 → 이론별 학습 링크, 공부 달력(D-day·학습 체크), 제강기능장 일정까지 한 화면에서 본다.

## 구조
- `raw/` — 원천 자료. `qnet_original/` Q-net 문제지 원본 15개(100회만 HWP), `qnet_text/` PDF 텍스트 추출본, 기출 정리 엑셀·출제기준 통합 엑셀.
- `data/` — 앱 데이터(JSON). `questions.json`·`topics.json`은 엑셀에서 생성, `curriculum.json`은 스크립트가 생성, `answers/<회차-교시-번호>.json`이 모범답안, `frame_guide.json`이 답안 뼈대 가이드, `schedule.json`이 시험일정(출처 포함).
- `data/factcheck/<id>.json` — 답안 주장별 팩트체크(`ok` 확인·`fix` 고침·`open` 공개 자료로 확인 못 함, 근거 URL 또는 검산). `data/lecture/<id>.json` — 음성 강의 대본. `data/audio.json` — 녹음 색인(스크립트 생성).
- `docs/audio/{F,M}/<id>.webm` — 여자·남자 선생님 음성(Opus). `app/lecture.js` — 강의 재생기.
- `app/index.html` — 앱 본체(바닐라 JS, 기록은 브라우저 localStorage). `app/data.js`·`dist/index.html`은 빌드 산출물.
- `scripts/` — `extract_questions.py`(엑셀→JSON) → `build_curriculum.py`(일정 배정) → `build_app.py`(번들), `check_links.py`(답안 링크 실접속 검사), `check_content.py`(답안·암기·팩트체크·대본 형식과 반응식 계수 검사), `source_text.py`(출처 본문 확인), `record_lectures.py`(강의 녹음).

## 작업 규칙
- 데이터를 바꾸면 `python -E -P scripts/build_app.py`로 다시 묶는다. 커리큘럼 규칙을 바꿀 때만 `build_curriculum.py`를 다시 돌린다(배정일이 바뀌므로 사용자 체크 기록과 어긋날 수 있음 — 먼저 확인).
- 모범답안은 `answers/127-1-1.json`의 스키마를 따른다. 새 답안은 `"status": "draft"`로 두고, 사용자가 교재와 대조해 확인한 것만 `"reviewed"`로 바꾼다.
- 답안을 고치면 같은 문항의 `memory`·`factcheck`·`lecture`도 함께 맞춘다. 끝나면 `python -E -P scripts/check_content.py <id…>`가 ERROR 0이어야 한다.
- 대본을 바꾸면 다시 녹음한다: `C:/Users/jinyu/.venvs/tts/Scripts/python.exe scripts/record_lectures.py <id…>` → `python -E -P scripts/record_lectures.py --index` → 빌드. 바뀐 대본만 녹음하고, 대본과 어긋난 녹음은 색인에서 빠진다. 음성 모델(Supertonic 3)은 이 PC에서만 돈다. 노트북이 절전에 들어가면 몇 배 느려진다.
- 대본은 한글과 `. , ? !`만 쓴다(숫자·기호·영문은 읽는 대로 한글로).
- `docs/audio`는 약 400 MB다(GitHub Pages 한도 1 GB). 전체를 다시 녹음하면 git 기록이 그만큼 커지므로 바뀐 문항만 녹음한다.
- J-STAGE·Springer·Nature는 자동 접속을 끊거나 503을 준다. `check_links.py`에서 이 세 곳의 실패는 링크가 죽었다는 뜻이 아니므로 브라우저로 확인한다.
- 학습 링크는 실제로 열리는 것만 넣는다. 추가·수정 후 `scripts/check_links.py`를 돌려 실패 0을 확인한다. URL을 지어내지 않는다.
- 139회 이전 Q-net 문제지는 한국산업인력공단 저작물이다. 앱·배포본에는 재구성 문장(questions.json `text`)만 쓰고, `raw/` 원문은 로컬 학습용으로만 둔다(140회부터 공공누리 적용 — Q-net 공지).
- 2027 시험일은 공고 요약 기사 기준이다(`schedule.json`의 note). 공고 원문 확인 후 갱신한다.
- 배포(주): GitHub 공개 저장소 `0toher0/metal-pe-study` → GitHub Pages(main 브랜치 `docs/`). `build_app.py`가 `docs/`를 만들고, 커밋 후 `git push`하면 배포된다(push 전 사용자 승인). `raw/` 원문은 `.gitignore`로 제외 — 절대 올리지 않는다.
- 기록 동기화: Cloudflare Worker `metal-study-sync`(https://metal-study-sync.st4gi720.workers.dev, `worker/`, KV `metal-study-kv`). 배포는 `worker/`에서 `npx wrangler@4.162.0 deploy`. 비밀값 `SYNC_PASS`는 사용자가 직접 설정(값 기록 금지). 새 헤더를 쓰면 worker.js의 CORS 허용 헤더와 허용 출처(ALLOWED)도 함께 고친다.
- 보조 배포: claude.ai 비공개 아티팩트(slug `522f5b26-64bc-4997-8337-610c3d77a2cd`, 파일 `index.html`·`data.js`, db 선언 — 소유자만 읽기·쓰기). 답안을 추가하면 빌드 후 `data.js`만 publish_files(patch)로 다시 올린다. 학습 기록 키(`progress/main` 문서, localStorage `mpe.v1`)는 바꾸지 않는다.
