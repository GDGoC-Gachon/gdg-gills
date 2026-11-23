# 시험 공부 작업 공간 설계 검토

## 제안

한 작업 폴더에서 여러 과목의 시험을 관리하고, 시험마다 문제 세트를 여러 번 만들고 풀 수 있게 한다. 홈은 다가오는 시험과 다음 공부 행동을 보여 준다. 과목과 시험 정보, 풀이 기록은 `.study/`에 남아 대시보드와 에이전트가 새 세션에서 함께 읽는다.

## 현재 확인한 구조

- `g-setup`은 과목 폴더 루트에 `STUDY.md`와 `agent.md`를 만들고 다음 스킬을 제안한다. `STUDY.md`는 시험 하나의 날짜, 범위, 자료 위치를 담고, `agent.md`는 다음 세션이 자료와 풀이 이력을 찾는 규칙을 담는다. gills 관리 블록은 시험 준비 요청에서 과목 폴더 루트의 `agent.md`를 먼저 읽으라고 안내한다. [setup 스킬](../skills/setup/SKILL.md), [gills 지침 관리 코드](../src/gills/context.py)
- 문제은행은 단일 시험의 `bank.json`을 독립 HTML로 만든다. 브라우저는 시험별 풀이 상태를 `localStorage`에 저장한다. 풀이 상태 키는 과목명, 시험명, 문항 수를 쓰므로, 같은 출처의 페이지에 문제 수가 같은 새 버전을 올리면 진행 상태가 섞일 수 있다. 완료한 풀이와 메모의 키에는 문제 내용의 해시(`bank_id`)가 별도로 들어간다. [문제은행 스킬](../skills/exam-quizbank-html/SKILL.md), [HTML 템플릿](../skills/exam-quizbank-html/assets/template.html)
- `quiz-feedback.json` v2는 `bank_id`와 완료한 풀이 전체(`attempts`)를 내보내고, 풀이마다 `attempt_id`와 완료 시각을 기록한다. v1 파일은 가장 최근 풀이 한 건만 담고 완료 시각이 없다. [피드백 형식](../skills/exam-quizbank-html/references/bank-schema.md#재생성용-피드백)
- 문제은행 스킬의 `serve_study.py`가 `127.0.0.1`에서 HTML을 내보내고, 채점이 끝난 풀이를 과목 폴더의 `.study/exams/<exam-id>/attempts/`에 저장한다. 메모는 같은 시험의 `feedback/`에 저장한다. `study_history.py`는 내려받은 JSON을 같은 경로로 가져온다. `exam_id`는 과목과 시험명을 정규화한 값의 해시이고, 일시와 범위는 기록마다 `meta`에 남는다. [로컬 서버](../skills/exam-quizbank-html/scripts/serve_study.py), [이력 가져오기](../skills/exam-quizbank-html/scripts/study_history.py)
- `gills` CLI는 설치 명령 `init`만 제공한다. 대시보드와 `gills study serve`는 제안 범위다. [CLI 코드](../src/gills/cli.py)
- 초기 흐름은 `g-setup`, `g-ask`, `g-wait-what`, `g-exam-quizbank-html`로 구성한다. 네 개의 추가 학습 스킬은 별도 PR에서 다뤄지고 있다. [현재 스킬 목록](../README.md#제공하는-스킬), [PR #33](https://github.com/GDGoC-Gachon/gdg-gills/pull/33)

## 현재 구현과 이 제안의 차이

아래 제안은 현재 구현에서 다음을 바꾼다. 각 항목은 구현 전에 결정이 필요하다.

| 항목 | 현재 구현 | 이 제안 |
|---|---|---|
| 관리 단위 | 과목 폴더 하나에 시험 하나 | 작업 폴더 하나에 여러 과목과 시험. 이 문서의 작업 폴더는 과목 폴더들을 묶는 상위 폴더다 |
| 문서 위치 | 과목 폴더 루트의 `STUDY.md`, `agent.md` | `.study/study.md`, `.study/agent.md`, `.study/workspace.json` |
| 시험 ID | 과목과 시험명의 해시. 일시와 범위가 바뀌어도 유지되지만, 이름을 고치면 ID가 달라지고 같은 이름의 다른 학기 시험은 한 폴더에 쌓여 읽을 때 `meta`의 일시로 가른다 | `workspace.json`에 등록한 안정적인 `exam_id`. 이름을 고쳐도 유지하고 다른 학기 시험에는 새 ID를 준다 |
| 시험별 폴더 | `attempts/`, `feedback/` | `banks/<bank-id>/`, `attempts/`, `notes.md` |
| 로컬 서버 | 스킬의 `serve_study.py`가 HTML 하나를 내보낸다 | `gills study serve`가 대시보드, 풀이 HTML, 저장 API를 함께 내보낸다 |
| 터미널 연결 | `prototypes/terminal-bridge` 실험은 서버가 Claude Code, Codex, Antigravity CLI를 직접 실행해 답을 받는다 | 이미 열어 둔 CLI 세션이 대기 요청을 읽어 처리한다 |

## Matt Pocock 원본에서 적용할 점

| 참고한 스킬 | 이번 설계에 적용할 점 |
|---|---|
| `teach` | 작업 폴더에 목표와 자료, HTML 단위 결과물, 다음 세션에 필요한 학습 기록을 둔다. 시험에서도 문제 세트 하나를 다시 열 수 있는 학습 단위로 둔다. [teach 원본](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/teach/SKILL.md) |
| `teach`의 학습 기록 | 다음 공부를 바꿀 증거와 정정된 오개념만 짧은 메모로 남긴다. 전체 풀이 이력은 시험 화면에서 자동 저장하고, 에이전트는 필요할 때 특정 결과를 읽는다. [학습 기록 형식](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/teach/LEARNING-RECORD-FORMAT.md) |
| `setup-matt-pocock-skills` | 기존 문서와 경로에서 정보를 먼저 찾고, 필요한 것만 물은 뒤 이후 세션이 읽을 지침을 설치한다. [setup 원본](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/engineering/setup-matt-pocock-skills/SKILL.md) |
| `handoff` | 세션을 넘길 메모에 필요한 결론과 다음 행동을 남기고 자료와 결과는 경로로 참조한다. [handoff 원본](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/skills/productivity/handoff/SKILL.md) |

## 폴더와 문서

```text
작업 폴더/
├── AGENTS.md 또는 CLAUDE.md    # 기존 내용과 gills 관리 블록을 보존하는 연결 지점
└── .study/
    ├── study.md              # 공부 목표, 사용 가능한 자료 위치, 개인 선호
    ├── agent.md              # 과목 찾기, 출처 확인, 기록 읽기와 쓰기 규칙
    ├── workspace.json        # 과목과 시험 ID, 이름, 시험일, 범위, 자료 참조
    └── exams/
        └── <exam-id>/
            ├── banks/
            │   └── <bank-id>/
            │       ├── bank.json
            │       └── quiz.html
            ├── attempts/
            │   └── <attempt-id>.json
            └── notes.md      # 근거가 생기면 남기는 짧은 학습 메모
```

`study.md`는 사람이 수정하는 공부 맥락이다. 시험일과 범위처럼 대시보드와 스킬이 공통으로 읽는 구조화 값은 `workspace.json`에 한 번만 기록한다. `agent.md`에는 작업 규칙만 둔다. `g-setup`은 과목 폴더 루트의 기존 `STUDY.md`와 `agent.md`를 발견하면 내용을 확인해 시험 레코드로 등록하고 원본 파일을 보존한다. 재실행 시 동일 시험을 찾아 확인된 변경만 반영한다.

`.study/agent.md`는 앱의 문서 경로로 정하고, 기존 루트 지침의 학습 작업 안내와 gills 스킬에서 명시적으로 참조한다. 그래야 이미 `CLAUDE.md`나 `AGENTS.md`가 있는 폴더에서도 기존 로딩 규칙과 함께 쓸 수 있다. [Codex 프로젝트 지침](https://developers.openai.com/codex/guides/agents-md), [Claude Code 프로젝트 지침](https://code.claude.com/docs/en/memory), [gills 지침 관리 코드](../src/gills/context.py)

시험 이름을 고쳐도 `exam_id`는 유지하고, 같은 이름의 다른 학기 시험에는 새 ID를 준다. 재출제마다 `bank_id`를 새로 만들고 이전 버전을 보존한다. 풀이 한 번의 `attempt_id`, 완료 시각, 시험과 세트 ID, 풀이 모드, 주제별 정답 개수, 오답과 미응답, 출처를 기록한다. 재전송한 같은 `attempt_id`는 한 건으로 저장한다. 개념을 이해했다는 기록에는 무엇을 설명하거나 풀었는지 근거를 `notes.md`에 한두 문장으로 남긴다.

## 첫 화면과 데이터 흐름

1. **홈**은 다가오는 시험을 날짜순으로 보여 주고, 시험별 최신 완료 풀이, 취약 주제와 **이어서 공부하기** 동작을 붙인다. 미응시와 시험일 미정은 그대로 표시한다.
2. **시험 상세**는 범위와 자료를 보여 주고, 문제 세트 버전, 풀이 이력, 오답으로 연결한다. 전체 응시와 오답만 다시 푼 결과에는 모드를 함께 표시한다. 표본도 함께 보여 작은 오답 세트를 전 범위 정답률로 읽는 일을 막는다.
3. **문제 풀이**는 기존 문제은행을 사용한다. 대시보드에서 열어 완료하면 시도 기록을 로컬에 저장한다. 다운로드한 HTML로 따로 풀었다면 피드백 JSON을 내보내고 대시보드에서 특정 시험에 가져온다. v1 파일에 실제 완료 시각이 빠졌으면 `가져온 시각`을 별도로 표시한다.
4. **다음 공부**에서 `g-ask`는 시험일과 최신 풀이를 참고해 다음 행동을 고르고, `g-wait-what`은 사용자가 지정한 오답이나 해설의 막힌 대목을 다시 설명한다. `g-exam-quizbank-html`은 해당 시험의 학습 자료와 피드백을 읽어 새 세트를 만든다.

로컬 실행 명령은 예를 들어 `gills study serve`로 둔다. 같은 `127.0.0.1` 주소에서 대시보드, 풀이 HTML, 저장용 HTTP API를 내보낸다. 대시보드가 브라우저 저장소를 통해 기존 `file://` 풀이를 자동 수집하기는 어렵다. HTTP 주소의 origin은 스킴, 호스트, 포트로 결정되고, `file://` origin 처리와 저장 공유는 브라우저에 맡겨져 있다. 이력의 기준을 `.study/` 파일에 두면 서버 재시작, 포트 변경, 브라우저 변경에서 데이터가 유지된다. [HTML Web Storage 표준](https://html.spec.whatwg.org/multipage/webstorage.html#dom-localstorage), [URL origin 표준](https://url.spec.whatwg.org/#concept-url-origin)

첫 버전의 AI 피드백은 기존 JSON으로 이어갈 수 있다. 이후 대시보드에 요청 상태가 필요하면 `대기`와 `완료`를 로컬에 기록하고, 사용자가 요청한 기존 CLI 세션이 결과를 읽고 피드백을 기록하는 흐름을 추가한다. 서버가 구독 인증 정보나 원격 AI API를 직접 다루는 일은 이 흐름에 필요하지 않다.

## 터미널 연결 범위

- **현재 CLI에 피드백 맡기기.** 대시보드에서 요청하면 로컬 서버가 시험, 세트, 풀이 ID로 대기 항목을 저장한다. 사용자가 이미 열어 둔 Codex나 Claude Code에 대기 요청을 처리하라고 하면, 그 세션이 해당 풀이를 읽고 응답을 기록한다. 브라우저는 요청 ID로 완료 여부와 응답을 확인한다. 서버와 에이전트는 입력과 출력이 정해진 경로를 공유한다.
- **브라우저에 터미널 띄우기.** 로컬 서버가 관리하는 새 셸을 열고, 브라우저와 셸의 입출력을 연결한다. macOS는 PTY, Windows는 ConPTY를 쓸 수 있다. 이미 열려 있는 외부 터미널에 붙으려면 해당 세션이 연결을 지원해야 한다. [node-pty](https://github.com/microsoft/node-pty), [Windows ConPTY 문서](https://learn.microsoft.com/en-us/windows/console/creating-a-pseudoconsole-session)

시험 피드백에는 첫 방식이면 충분하다. 터미널 화면이 실제로 필요해지면 로컬 접근 범위, 셸의 수명, 연결 권한을 정한 뒤 두 번째 방식을 검토한다.

## 구현 순서와 완료 기준

| 단계 | 확인할 결과 |
|---|---|
| 1. 작업 공간 초기화와 등록 | `g-setup`으로 기존 `STUDY.md`와 새 시험을 등록한다. 재실행해도 시험이 중복되지 않고 기존 지침과 메모가 보존된다. |
| 2. 대시보드와 풀이 저장 | 과목 두 개에서 시험을 세 개 등록하고, 하나의 시험에서 두 세트를 풀어 각 기록이 정확한 시험과 세트에 나타난다. 열려 있는 탭에서 완료 요청을 다시 보내도 한 건이다. 서버를 재시작하거나 포트를 바꿔도 이전 이력이 복원된다. |
| 3. 가져오기와 재출제 | 이전 v1 피드백 JSON을 명시적으로 골라 가져온다. 현재 시험과 일치하는 학습 자료와 피드백으로 새 문제 세트를 만들고, 이전 세트와 풀이 기록은 계속 열 수 있다. 단일 HTML을 내려받아 오프라인에서 채점할 수 있다. |

여러 기기에서 같은 기록을 동시에 써야 한다는 요구가 확인되면 그때 동기화와 사용자 계정을 검토한다. 첫 버전은 로컬 파일과 기존 HTML을 이용해 다과목 시험 준비 흐름을 한 번 완주하는 데 초점을 둔다.
