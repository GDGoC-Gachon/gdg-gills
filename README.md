# gdg-gills

GDGoC Gachon이 제공하는 에이전트 스킬 모음. CLI 하나로 원하는 프로젝트의 Claude Code, Codex에 설치한다.

## 스킬 형식

스킬 하나는 `skills/<name>/` 폴더 하나다. CLI는 이 폴더만 읽는다.

- `SKILL.md`의 frontmatter는 `name`, `description` 두 키만 쓴다. 다른 키가 있으면 Codex가 스킬을 목록에서 뺀다.
- `name`은 폴더명과 같고 `^[a-z0-9-]+$`를 따른다. 설치될 때 `g-<name>`이 된다.
- `references/`, `scripts/`, `assets/` 같은 보조 파일은 자유롭게 둔다. 본문에서는 `<스킬폴더>/scripts/build.py`처럼 스킬 폴더 기준 상대 경로로 가리킨다.

## 스킬 목록

| 이름 | 설명 |
|---|---|
| `exam-quizbank-html` | 강의자료와 시험 공지로 오프라인 단일 HTML 문제은행을 만든다 |
