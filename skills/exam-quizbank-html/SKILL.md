---
name: exam-quizbank-html
description: 시험 대비 문제은행 HTML을 만들거나 로컬에서 열어 풀이를 .study에 자동 저장하고, 쌓인 풀이 이력을 반영해 다시 만들 때 사용
---

# 시험 대비 문제은행 (오프라인 HTML)

**학습 자료, 시험 공지, 보충 자료(선택)**를 받아, 시험 직전 점검용 문제은행을 **단일 HTML 파일** 하나로 만든다. PC, 모바일에서 네트워크 없이 열리고, 학습/시험/오답/별표 모드와 풀이 기록을 갖는다. 디자인, 폰트, 인터랙션은 이 폴더의 템플릿에 고정되어 있으므로 **템플릿을 고치지 말고 `bank.json`만 쓴다.**

## 폴더 구성

- `assets/template.html`: 틀. 교체 지점은 `<script id="bank">` 블록과 `/*__FONT_FACE__*/` 두 곳뿐이며 `scripts/build.py`가 처리한다.
- `assets/fonts/`: Pretendard 서브셋(Regular, Bold, woff, OFL). 빌드 시 base64로 내장된다.
- `assets/example-bank.json`, `assets/example.html`: 6문항 예시와 그 결과물. 해설 깊이의 기준으로 삼는다. 형식이 헷갈리면 이걸 본다.
- `scripts/build.py`: `bank.json` → HTML. `scripts/verify.py`: 정적 검증. `scripts/qa.py`: Playwright 동작 검증(선택). `scripts/qa_mobile.py`: 6개 기기 프로필 레이아웃 검증(선택).
- `references/bank-schema.md`: 필드 정의와 유형별 예시, 해설 블록 작성법, 채점 규칙. `references/design-tokens.md`: 색과 타이포 토큰, 출처.

## 절차

### 1. 자료 읽기

1. 과목 폴더 루트에 `agent.md`가 있으면 먼저 읽는다. `STUDY.md`와 거기에 명시된 시험 공지와 자료, 그리고 첨부 파일을 읽는다. PDF, PPTX, DOCX는 file-reading / pdf-reading 스킬 절차대로 읽고 슬라이드는 출처 표기에 쓸 페이지 번호를 보존한다.
2. **시험 공지**에서 `meta`를 뽑는다: 과목, 시험명, 일시, 장소, 범위, 문항 형식, 교수 당부. 공지가 없으면 자료로 추정하고 `note`에 “공지 없음, 자료 기준으로 추정”이라고 적는다.
3. 범위 밖 자료는 뺀다. 공지가 강조한 주제는 비중을 올린다.
4. 보충 자료가 있으면 **본 자료보다 더 강조된 내용**을 우선 출제 후보로 둔다.
5. 새 풀이 JSON이 있으면 가져오고 `.study`에 쌓인 해당 시험의 이력을 읽는다. 과목 폴더 선택, JSON 가져오기, 이력 반영은 [`references/bank-schema.md`의 재생성용 피드백](references/bank-schema.md#재생성용-피드백)을 따른다. 이력 저장만 요청받았으면 JSON을 가져온 뒤 새로 보관한 건수를 알려준다.

기존 문제은행 HTML을 자동 저장 모드로 열어 달라는 요청이면 해당 파일과 과목 폴더를 찾아 6단계의 로컬 실행 명령을 실행한다.

### 2. 출제 설계

- 문항 수: 기본 **1주차당 6~8문항**, 최소 20, 최대 60. 사용자가 수를 말하면 그대로.
- 유형 비율 기본 `mc` 50% / `blank` 20% / `short` 20% / `ox` 10%. 공지에 서술형이 많으면 `short`를 늘리고, 객관식만이면 10% 이하로.
- `topic` 4~8개, 개념명으로. `difficulty` 1~3을 대략 3:5:2.

### 3. bank.json 작성

`references/bank-schema.md`를 읽고 그 형식대로 과목 폴더에 `bank.json`을 Write 한다. 핵심 규칙만 다시 적으면:

- **근거 없는 문항 금지.** 모든 문항에 `source`("3주차 슬라이드 p.12"). 자료에 없으면 내지 않는다.
- 객관식 오답은 같은 자료의 인접 개념. `answer`는 0부터 시작하는 인덱스.
- `blank`는 `____` 하나. `short`는 단답만, `answer`는 인정 답안 배열. `ox`는 `true`/`false`.
- **해설은 학습 모드의 본체다.** 이 파일을 학습 모드로 쓰는 사람은 대부분 개념이 거의 없는 상태에서 일단 찍고 해설로 공부한다. 그래서 문항마다 세 겹으로 쓴다.
  - `concept`: 풀기 위해 알아야 할 개념을 쉬운 말로 2~3문장. 문제에 나온 용어를 자료의 정의대로 풀어 쓴다.
  - `explanation`: 왜 정답인지 단계별로(`\n`으로 줄 나눔, `1. 2. 3.`이면 번호 목록). 계산은 단위 변환까지. 80자 이상.
  - `why_wrong`: 오답 보기마다 왜 틀렸는지, 어떤 개념과 헷갈린 건지 한두 문장. 채점 후 그 보기 바로 아래에 뜬다. OX는 반대 답을 고른 사람에게 하는 설명.
- 쉬운 말로 풀되 **자료에 없는 사실, 숫자, 비유는 쓰지 않는다.** "마치 ~처럼"식 유추로 내용을 보태지 않는다. 교재 문장을 그대로 베끼지도 않는다.
- em dash(U+2014)와 가운뎃점(U+00B7) 문자는 어디에도 쓰지 않는다(verify.py가 실패시킨다). 구분은 쉼표, 슬래시, 괄호로.

### 4. 빌드

```bash
python3 <스킬폴더>/scripts/build.py bank.json "{과목}_{시험명}_문제은행.html"
```
네트워크 없이 동작한다. 폰트를 빼야 할 이유가 있을 때만 `--no-font`.

### 5. 검증 (보내기 전 필수)

```bash
python3 <스킬폴더>/scripts/verify.py "{출력}.html"   # 종료 코드 0이어야 함
python3 <스킬폴더>/scripts/qa.py "{출력}.html"         # playwright 있으면. 없으면 3으로 끝나며 건너뜀
python3 <스킬폴더>/scripts/qa_mobile.py "{출력}.html"  # 320~844px 기기 프로필에서 가로 스크롤, 글자 잘림, 겹침 검사
```
`verify.py`가 ERRORS를 내면 `bank.json`을 고치고 4부터 다시. 외부 URL은 0개여야 한다.

### 6. 전달

같은 컴퓨터에서 풀 문제은행이면 과목 폴더를 지정해 로컬 서버를 실행한다. 출력한 브라우저 주소와 HTML 파일을 전달한다. 포트가 이미 사용 중이면 `--port 0`으로 실행한다.

```bash
python3 <스킬폴더>/scripts/serve_study.py <과목폴더> "{출력}.html"
```

이 주소에서 채점이 끝난 풀이와 피드백 메모는 `.study`에 자동 저장된다. HTML 파일을 직접 열어 푼 이력과 메모는 **풀이 이력 JSON 저장**으로 옮길 수 있다. 답장에 문항 수, 유형, 주요 주제와 자료 부족으로 다루지 못한 주제를 짧게 적는다. 이력을 읽었으면 참고한 풀이 건수와 바뀐 출제 사항, 반영하기 어려웠던 주요 항목의 이유를 덧붙인다.

## 템플릿을 고쳐야 할 때

색만이면 `assets/template.html`의 `:root` 토큰만 바꾼다(`references/design-tokens.md`). 동작을 바꾸면 `assets/example-bank.json`으로 다시 빌드해 `scripts/qa.py`를 통과시키고 `assets/example.html`을 갱신한다. 생성된 문제은행 파일 하나에만 땜질하지 않는다.
