# report.json 형식

`scripts/build.py`가 읽는 내용 파일이다. 형식이 틀리면 빌드가 틀린 곳을 전부 알려 주고 멈춘다.

## 최상위

```json
{
  "kind": "research",
  "title": "문서 제목",
  "subtitle": "과목, 팀 이름 같은 보조 제목 (선택)",
  "authors": ["이름"],
  "date": "2026-11-24",
  "summary": "문서 전체를 두세 문장으로. 빈 줄로 문단을 나눈다.",
  "chapters": [],
  "sources": []
}
```

- `kind`: `research`(조사 보고), `team`(팀 프로젝트), `study`(공부 정리) 중 하나.
- `date`: `YYYY-MM-DD`.
- `개요`(제목, 작성자, 요약, 챕터 목록)와 `출처` 챕터는 빌드가 만든다. `chapters`에 넣지 않는다.

## 챕터

```json
{"role": "findings", "title": "챕터 제목 (선택)", "blocks": []}
```

`role`은 문서 종류마다 정해져 있고 **표의 순서대로만** 쓴다. `title`을 비우면 표의 이름이 제목이 된다.

| kind | role | 이름 | 필수 | 여러 개 |
|---|---|---|---|---|
| `research` | `background` | 조사 배경과 질문 | 예 | 아니오 |
| | `findings` | 조사 내용 | 예 | 예 |
| | `analysis` | 비교와 해석 | 아니오 | 아니오 |
| | `conclusion` | 결론 | 예 | 아니오 |
| `team` | `goal` | 목표와 범위 | 예 | 아니오 |
| | `progress` | 진행 내용 | 예 | 예 |
| | `roles` | 역할과 일정 | 예 | 아니오 |
| | `issues` | 문제와 결정할 것 | 아니오 | 아니오 |
| | `next` | 다음 할 일 | 예 | 아니오 |
| `study` | `scope` | 범위와 목표 | 예 | 아니오 |
| | `concepts` | 핵심 개념 | 예 | 예 |
| | `examples` | 예제와 풀이 | 아니오 | 예 |
| | `pitfalls` | 헷갈리는 점 | 아니오 | 아니오 |
| | `check` | 스스로 점검 | 예 | 아니오 |

- 여러 개를 쓸 수 있는 role은 주제마다 챕터를 나누고 `title`을 준다. 예: `findings` 세 개를 "국내 사례", "해외 사례", "비용"으로.
- `check` 챕터에는 `check` 블록이 하나 이상 있어야 한다.
- `research`와 `study`는 `sources`가 하나 이상 있어야 한다.

## 블록

| type | 필드 | 쓰는 곳 |
|---|---|---|
| `heading` | `text` | 챕터 안의 소제목. 사이드바에 하위 항목으로 뜬다 |
| `text` | `text` | 문단. 빈 줄로 문단을 나눈다 |
| `list` | `items`, `ordered`(선택) | 목록. `ordered: true`면 번호 목록 |
| `table` | `columns`, `rows`, `caption`(선택) | 표. 각 행의 칸 수는 `columns`와 같아야 한다. 칸은 문자열이나 숫자이고 빈 칸은 `""` |
| `callout` | `text`, `tone`(선택), `title`(선택) | 강조 상자. `tone`은 `key`(핵심), `warn`(주의), `note`(참고) |
| `quote` | `text`, `source`(선택) | 인용문. `source`는 출처 id |
| `code` | `text`, `lang`(선택) | 코드, 명령, 수식 전개 |
| `terms` | `items`: `{term, desc}` | 용어와 뜻 |
| `check` | `items`: `{q, a}` | 질문을 누르면 답이 펼쳐진다 |
| `tasks` | `items`: `{task, owner, due, status}` | 할 일 표. `status`는 `done`, `doing`, `todo` |
| `image` | `src`, `alt`, `caption`(선택) | 그림. `src`는 `report.json` 기준 상대 경로이고 HTML 안에 내장된다 |
| `chart` | `kind`, `title`, `labels`, `series`, `unit`(선택), `highlight`(선택) | 막대 차트와 선 차트. 아래 "차트" 참고 |
| `diagram` | `kind`, `title`(선택)과 종류별 필드 | 단계 흐름, 순서도, 컴포넌트, 시퀀스, 계층, 타임라인. 아래 "다이어그램" 참고 |

이미지는 png, jpg, gif, webp, svg이고 하나에 5MB까지다.

## 차트

숫자만 적으면 빌드가 그린다. 색, 축, 눈금은 정해져 있어 고를 수 없다. 값은 그림 아래 "표로 보기"에 전부 남는다.

```json
{"type": "chart", "kind": "bar", "title": "종류별 등록 수", "unit": "건", "highlight": "우산",
 "labels": ["우산", "지갑", "충전기"],
 "series": [{"name": "등록 수", "values": [9, 7, 6]}]}
```

| kind | 쓰는 때 | 제한 |
|---|---|---|
| `bar` | 항목끼리 크기를 비교할 때 | 항목 2~20개, 값은 0 이상 |
| `line` | 시간에 따른 변화를 볼 때. `labels`는 시간 순서 | 항목 2~60개 |

- `title`은 필수다. 무엇을 그린 것인지 제목이 말해야 한다. 차트의 `title`, `labels`, 계열 `name`에는 굵게나 출처 표기를 쓰지 않는다.
- `labels`는 서로 달라야 한다. 값은 0이거나 크기가 0.000001 이상 1,000조 이하인 숫자이고, 소수는 여섯째 자리까지 쓴다.
- 선 차트의 `labels`가 길면 겹치지 않게 일부만 표시된다. 짧게 쓴다(`3월 2주`).
- `series`는 4개까지이고 각 `values`의 개수는 `labels`와 같아야 한다. 계열이 둘 이상이면 `name`이 필수다.
- `highlight`는 계열이 하나인 막대 차트에서 강조할 항목 하나다. 나머지는 회색이 된다. 문서가 말하려는 항목이 있을 때만 쓴다.
- 단위가 다른 두 값을 한 차트에 넣지 않는다. 차트를 둘로 나눈다.
- 항목이 하나면 차트가 아니라 글로 쓴다. 비율을 보이려는 것이면 막대 차트에 값을 퍼센트로 적는다.

## 다이어그램

```json
{"type": "diagram", "kind": "flow", "title": "신청에서 승인까지",
 "steps": [{"label": "신청", "desc": "양식을 낸다"}, {"label": "검토"}, {"label": "승인"}]}

{"type": "diagram", "kind": "tree", "title": "구성",
 "root": {"label": "앱", "children": [{"label": "등록"}, {"label": "찾기", "children": [{"label": "검색"}]}]}}

{"type": "diagram", "kind": "timeline", "title": "일정",
 "items": [{"when": "11-20", "label": "초안", "status": "done"}, {"when": "12-01", "label": "발표", "desc": "강의실"}]}
```

| kind | 쓰는 때 | 필드 | 제한 |
|---|---|---|---|
| `flow` | 갈림길 없이 순서대로 가는 절차 | `steps`: `{label, desc}` | 2~8단계. 5단계까지는 가로로 놓인다 |
| `flowchart` | 판단에 따라 갈리거나 되돌아가는 순서도 | `nodes`: `{id, label, shape}`, `edges`: `{from, to, label}` | 노드 2~24개 |
| `component` | 시스템을 이루는 부분과 그 관계. 묶음 안에 묶음을 넣을 수 있다 | `nodes`: `{id, label, shape, group}`, `groups`: `{id, label, parent}`, `edges` | 노드 2~24개, 묶음 8개, 3단계 |
| `sequence` | 여럿이 시간 순서로 주고받는 일 | `participants`: `{id, label}`, `messages`: `{from, to, text, kind}` | 참여자 2~8명, 메시지 30개 |
| `tree` | 포함 관계, 분류, 구성 | `root`: `{label, desc, children}` | 4단계, 40항목까지 |
| `timeline` | 날짜가 있는 일정 | `items`: `{when, label, desc, status}` | `status`는 `done`, `doing`, `todo` (선택) |

- `desc`는 모두 선택이고 한 줄로 짧게 쓴다. 다이어그램의 `title`에는 굵게나 출처 표기를 쓰지 않는다.

## 순서도, 컴포넌트, 시퀀스

이 셋은 Mermaid가 그린다. `report.json`에는 노드와 화살표만 적고, 위치와 모양과 색은 정할 수 없다. Mermaid 문법을 직접 쓰지 않는다. 그림 아래 "글로 보기"에 같은 내용이 글로 남는다.

### 순서도 (`flowchart`)

```json
{"type": "diagram", "kind": "flowchart", "title": "로그인",
 "nodes": [{"id": "s", "label": "시작", "shape": "start"},
           {"id": "q", "label": "비밀번호가 맞나?", "shape": "decision"},
           {"id": "ok", "label": "첫 화면으로 간다", "shape": "end"},
           {"id": "retry", "label": "다시 입력한다"}],
 "edges": [{"from": "s", "to": "q"}, {"from": "q", "to": "ok", "label": "예"},
           {"from": "q", "to": "retry", "label": "아니오"}, {"from": "retry", "to": "q"}]}
```

- `shape`: `start`(파란 둥근 끝), `end`(초록 둥근 끝), `step`(네모, 기본값), `decision`(노란 육각형).
- `decision`에서 나가는 화살표는 2개 이상이고 각각 `label`(예, 아니오 같은 16자 이내)이 필수다.
- `direction`: `TD`(위에서 아래, 기본값) 또는 `LR`(왼쪽에서 오른쪽). 단계가 적고 옆으로 긴 흐름은 `LR`이 읽기 좋다.
- 노드 `label`은 40자까지이고 길면 자동으로 줄이 바뀐다. 짧게 쓴다.

### 컴포넌트 (`component`)

```json
{"type": "diagram", "kind": "component", "title": "앱을 이루는 부분",
 "groups": [{"id": "app", "label": "앱"}, {"id": "ui", "label": "화면", "parent": "app"}],
 "nodes": [{"id": "user", "label": "학생", "shape": "actor"},
           {"id": "reg", "label": "등록 화면", "group": "ui"},
           {"id": "db", "label": "저장소", "shape": "db", "group": "app"},
           {"id": "push", "label": "브라우저 알림", "shape": "external"}],
 "edges": [{"from": "user", "to": "reg"}, {"from": "reg", "to": "db", "label": "저장"},
           {"from": "reg", "to": "push", "label": "허용한 사람만", "dashed": true}]}
```

- `shape`: `box`(기본값), `db`(저장소, 노란 원통), `actor`(사람, 파란 둥근 끝), `external`(바깥 서비스, 점선 테두리).
- `groups`의 `parent`로 묶음 안에 묶음을 넣는다. 3단계까지다. 노드는 `group`으로 묶음에 넣는다.
- 화살표 없이 `groups`와 `nodes`만 적으면 포함 관계만 보여 주는 중첩 그림이 된다. 이때는 `direction`을 기본값(`LR`)으로 두면 노드가 위아래로 쌓여 좁은 화면에 맞는다.
- `dashed: true`는 점선 화살표다. 선택적이거나 간접적인 관계에 쓴다.
- `direction`의 기본값은 `LR`이다.

### 시퀀스 (`sequence`)

```json
{"type": "diagram", "kind": "sequence", "title": "등록하면 알림이 가기까지",
 "participants": [{"id": "web", "label": "등록 화면"}, {"id": "server", "label": "서버"}],
 "messages": [{"from": "web", "to": "server", "text": "등록 요청"},
              {"kind": "note", "over": ["server"], "text": "값을 검사한다"},
              {"from": "server", "to": "web", "text": "등록 번호", "kind": "reply"}]}
```

- `messages`는 위에서 아래로 시간 순서다. `kind`: `call`(실선, 기본값), `reply`(점선, 응답), `note`(참여자 위에 얹는 메모. `over`에 참여자 한두 명).
- `numbered: true`를 주면 메시지에 번호가 붙는다.
- 메모가 길면 상자 안에서 줄이 바뀐다. 띄어쓰기 없이 일곱 자를 넘는 낱말은 붙임표로 끊기니 띄어 쓴다.
- 참여자 이름은 20자, 메시지는 40자까지다.

### 알아둘 것

- 빌드하는 곳에 Playwright와 브라우저가 있으면 그림을 미리 그려 문서에 넣는다. 읽는 쪽에서는 스크립트 없이도 보이고, 넓은 화면용과 좁은 화면용이 함께 들어 있어 화면 폭에 맞는 쪽이 보인다.
- 없으면 Mermaid를 문서에 내장한다. 파일이 약 2.9MB 커지고, 그림은 문서를 여는 브라우저가 그린다. 스크립트가 꺼져 있거나 Mermaid가 실행되지 못하면 "글로 보기"의 내용이 대신 보인다.
- 어느 쪽으로 넣었는지는 빌드 출력의 `그림:` 줄이 알려 준다.
- 휴대폰에서는 옆으로 흐르는 그림이 위에서 아래로 바뀌고, 넘치면 조금 줄어든다. 그래도 넘치는 그림(참여자가 많은 시퀀스, 노드가 많은 그림)은 그 그림만 옆으로 밀어서 본다. 노드 12개 안팎, 참여자 4명 안팎으로 나누면 휴대폰에서도 읽기 좋다.

## 글 안에서 쓰는 표기

`text`, `items`, 표의 칸, `desc`, `q`, `a`, `caption`에서 세 가지만 쓴다. HTML 태그는 글자 그대로 보인다.

- `**굵게**`: 영문이나 숫자에 바로 붙은 `**`는 굵게로 보지 않는다. `2**10` 같은 식은 `` `코드` ``로 감싼다.
- `` `코드` ``
- `[^출처id]`: 그 자리에 출처 번호가 붙고 누르면 출처로 간다. `sources`에 없는 id면 빌드가 실패한다. 글에 `[^`로 시작하는 표기를 그대로 보여야 하면 `` `코드` ``로 감싼다.

## 출처

```json
{"id": "kim2024", "title": "자료 제목", "author": "지은이", "publisher": "발행처",
 "date": "2024-03-02", "url": "https://example.com/doc", "accessed": "2026-11-20", "note": "3장, 41쪽"}
```

- `id`(영문, 숫자, `-`, `_`)와 `title`만 필수다.
- `url`은 `http://`나 `https://`로 시작해야 한다. 웹 자료는 `accessed`(확인한 날짜)를 적는다.
- 수업에서 받은 학습 자료나 팀 문서처럼 주소가 없는 것은 `note`에 어디서 볼 수 있는지와 쪽 번호를 적는다.
- `sources`에 적은 것은 본문에서 인용하지 않아도 출처 챕터에 전부 나온다. 빌드는 인용하지 않은 id를 알려 준다.
