# gdg-gills

GDGoC Gachon의 에이전트 스킬을 내 프로젝트의 Claude Code와 Codex에 한 번에 설치하는 도구입니다.

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init
```

## 설치

1. uv를 설치합니다. 이미 있다면 건너뜁니다.

   ```bash
   # macOS, Linux
   curl -LsSf https://astral.sh/uv/install.sh | sh

   # Windows (PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. 스킬을 설치할 프로젝트의 루트 폴더에서 실행합니다. 레포를 클론할 필요는 없습니다.

   ```bash
   uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init
   ```

`gills init` 뒤에 붙일 수 있는 옵션은 다음과 같습니다.

| 옵션 | 설명 | 예시 |
|---|---|---|
| 대상 경로 | 현재 폴더 대신 지정한 폴더에 설치합니다 | `gills init ../my-project` |
| `--agent` | 설치할 에이전트를 고릅니다. 생략하면 둘 다 설치합니다 | `gills init --agent claude` |

## 설치 확인

설치가 끝나면 프로젝트에 다음이 생깁니다.

| 에이전트 | 스킬 폴더 | 스킬 목록이 적히는 파일 |
|---|---|---|
| Claude Code | `.claude/skills/g-<스킬 이름>/` | `CLAUDE.md` |
| Codex | `.agents/skills/g-<스킬 이름>/` | `AGENTS.md` |

스킬은 Claude Code에서 `/g-exam-quizbank-html`, Codex에서 `$g-exam-quizbank-html`처럼 부릅니다. 스킬이 보이지 않으면 에이전트 세션을 새로 엽니다.

## 업데이트

설치 명령에 `--refresh`를 붙여 다시 실행합니다. uv에 남아 있는 이전 버전 대신 최신 스킬을 받습니다. 더 이상 제공하지 않는 스킬은 이때 함께 지워집니다.

```bash
uvx --refresh --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init
```

특정 시점의 스킬로 고정하려면 URL 끝에 커밋 SHA를 붙입니다.

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills@<커밋 SHA> gills init
```

## 주의할 점

- `g-`로 시작하는 스킬 폴더는 gills가 관리합니다. 직접 만든 스킬에 `g-`를 붙이면 다음 설치 때 지워질 수 있습니다.
- `CLAUDE.md`와 `AGENTS.md`에서 `<!-- BEGIN gills (managed) -->`부터 `<!-- END gills (managed) -->`까지는 설치할 때마다 새로 쓰입니다. 직접 쓰는 내용은 이 블록 밖에 둡니다.

## 제공하는 스킬

| 스킬 | 하는 일 |
|---|---|
| `exam-quizbank-html` | 강의자료와 시험 공지로 오프라인에서 열리는 문제은행 HTML을 만듭니다 |

## 스킬 추가하기

스킬 하나는 `skills/<스킬 이름>/` 폴더 하나입니다.

- `SKILL.md`의 frontmatter에는 `name`과 `description`만 씁니다.
- `name`은 폴더 이름과 같아야 하고, 소문자와 숫자를 하이픈으로 잇습니다.
- `references/`, `scripts/`, `assets/` 같은 보조 파일은 자유롭게 둡니다. 본문에서는 `<스킬폴더>/scripts/build.py`처럼 스킬 폴더 기준 경로로 가리킵니다.

PR을 올리면 형식 검사와 설치 테스트가 자동으로 실행됩니다. 로컬에서는 다음 명령으로 확인합니다.

```bash
uv run pytest
```
