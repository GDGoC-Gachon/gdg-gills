# gdg-gills

GDGoC Gachon이 제공하는 에이전트 스킬 모음. CLI 하나로 원하는 프로젝트의 Claude Code, Codex에 설치한다.

## 설치

[uv](https://docs.astral.sh/uv/)만 있으면 된다. 레포를 클론하지 않는다.

```bash
# 현재 폴더에 Claude Code, Codex용으로 설치
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init

# 대상 경로와 에이전트 지정
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init ../my-project --agent claude
```

특정 버전으로 고정하려면 URL 끝에 태그를 붙인다: `git+https://github.com/GDGoC-Gachon/gdg-gills@v0.1.0`

| 에이전트 | 설치 위치 | 관리 블록 |
|---|---|---|
| `claude` | `.claude/skills/g-<name>/` | `CLAUDE.md` |
| `codex` | `.agents/skills/g-<name>/` | `AGENTS.md` |

관리 블록은 `<!-- BEGIN gills (managed) -->`부터 `<!-- END gills (managed) -->`까지이며 설치한 스킬 목록과 호출명을 담는다. `init`마다 통째로 다시 쓰므로 블록 밖에 작성한다.

`g-` 접두어는 gills 전용이다. `init`은 이 접두어로 시작하지만 현재 스킬 목록에 없는 항목을 지우므로, 직접 만든 스킬에는 `g-`를 붙이지 않는다. 스킬 폴더 자체가 심볼릭 링크면 정리를 건너뛴다.

## 스킬 형식

스킬 하나는 `skills/<name>/` 폴더 하나다. CLI는 이 폴더만 읽는다.

- `SKILL.md`의 frontmatter는 `name`, `description` 두 키만 쓴다. 다른 키가 있으면 Codex가 스킬을 목록에서 뺀다.
- `name`은 폴더명과 같고 `^[a-z0-9-]+$`를 따른다. 설치될 때 `g-<name>`이 된다.
- `references/`, `scripts/`, `assets/` 같은 보조 파일은 자유롭게 둔다. 본문에서는 `<스킬폴더>/scripts/build.py`처럼 스킬 폴더 기준 상대 경로로 가리킨다.

## 스킬 목록

| 이름 | 설명 |
|---|---|
| `exam-quizbank-html` | 강의자료와 시험 공지로 오프라인 단일 HTML 문제은행을 만든다 |

## 개발

```bash
uv run pytest
```
