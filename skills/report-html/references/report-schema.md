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

이미지는 png, jpg, gif, webp, svg이고 하나에 5MB까지다.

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
