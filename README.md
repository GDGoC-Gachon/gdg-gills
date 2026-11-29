<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.png">
  <img src=".github/assets/banner.png" alt="gdg-gills 배너" width="100%">
</picture>

# gdg-gills

GDGoC Gachon의 에이전트 스킬을 내 프로젝트의 Claude Code와 Codex에 한 번에 설치하는 도구입니다.

[![test](https://github.com/GDGoC-Gachon/gdg-gills/actions/workflows/test.yml/badge.svg)](https://github.com/GDGoC-Gachon/gdg-gills/actions/workflows/test.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![uv](https://img.shields.io/badge/uv-ready-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)

</div>

## 설치

1. git과 uv가 필요합니다. uv가 없다면 설치합니다.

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
| `--agent` | 설치할 에이전트를 `claude`, `codex` 중에서 고릅니다. 쉼표로 여럿을 적을 수 있고, 생략하면 둘 다 설치합니다 | `gills init --agent codex` |

## 설치 확인

설치가 끝나면 프로젝트에 다음이 생깁니다.

| 에이전트 | 스킬 폴더 | 스킬 목록이 적히는 파일 |
|---|---|---|
| Claude Code | `.claude/skills/g-<스킬 이름>/` | `CLAUDE.md` |
| Codex | `.agents/skills/g-<스킬 이름>/` | `AGENTS.md` |

스킬은 Claude Code에서 `/g-exam-quizbank-html`, Codex에서 `$g-exam-quizbank-html`처럼 부릅니다. 스킬이 보이지 않으면 에이전트 세션을 새로 엽니다.

## 받은 API 키로 바로 쓰기

Claude Code나 Codex 구독이 없어도, 운영진에게 받은 API 키가 있으면 `gills bridge`로 설정해 바로 쓸 수 있습니다. `gills init`을 실행한 폴더에서 실행합니다.

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills bridge
```

키를 붙여 넣으면 화면에는 보이지 않습니다. 키 앞부분을 보고 에이전트를 고릅니다.

| 키 | 에이전트 | 하는 일 |
|---|---|---|
| `sk-ant-`로 시작 | Claude Code | 프로젝트의 `.claude/settings.local.json`에 키를 적고, `~/.claude.json`에 첫 실행 안내 완료와 이 키의 사용 승인을 적습니다. git 저장소라면 `.claude/settings.local.json`을 `.gitignore`에 넣습니다 |
| 그 밖의 `sk-`로 시작 | Codex | `codex login --with-api-key`로 키를 저장합니다. 이 컴퓨터의 Codex 전체에 적용됩니다 |

설정이 끝나면 에이전트를 한 번 시험 실행해 키가 동작하는지 알려 줍니다.

- Codex에 이미 로그인되어 있으면 덮어쓰지 않고 멈춥니다. 바꾸려면 `gills bridge --force`로 실행합니다.
- Claude Code를 처음 실행하면 폴더 신뢰 화면이 나옵니다. "Yes, I trust this folder"를 고릅니다.
- `.claude/settings.local.json`이 이미 git에 올라가 있는 저장소에서는 키를 적지 않고 멈춥니다. `.gitignore`에 넣어도 계속 추적되어 키가 커밋에 실려 나가기 때문입니다. 안내대로 `git rm --cached .claude/settings.local.json`을 실행해 커밋한 뒤 다시 실행합니다.
- 키가 들어가는 파일은 새로 만들 때 본인만 읽을 수 있게(0600) 만듭니다. 이미 있던 파일의 권한은 바꾸지 않습니다.

### 키 지우기

행사가 끝나면 받은 키를 지웁니다.

| 에이전트 | 지우는 방법 |
|---|---|
| Claude Code | 프로젝트의 `.claude/settings.local.json`에서 `ANTHROPIC_API_KEY` 줄을 지웁니다. 다른 설정이 없다면 파일을 지워도 됩니다 |
| Codex | `codex logout`을 실행합니다 |

## 업데이트

설치 명령에 `--refresh`를 붙여 다시 실행합니다. uv에 남아 있는 이전 버전 대신 최신 스킬을 받습니다.

```bash
uvx --refresh --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init
```

특정 시점의 스킬로 고정하려면 URL 끝에 커밋 SHA를 붙입니다. 그 시점 뒤에 추가된 스킬은 설치되지 않고, 이미 있었다면 지워집니다.

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills@<커밋 SHA> gills init
```

## 주의할 점

- 스킬 폴더 안에서 `g-`로 시작하는 항목은 gills가 관리합니다. 설치할 때마다 현재 제공 목록에 없는 `g-` 항목(폴더, 파일, 링크)을 지우므로, 직접 만든 스킬에는 `g-`를 붙이지 않습니다.
- `CLAUDE.md`와 `AGENTS.md`에서 `<!-- BEGIN gills (managed) -->`부터 `<!-- END gills (managed) -->`까지는 설치할 때마다 새로 쓰입니다. 직접 쓰는 내용은 이 블록 밖에 둡니다.

## 제공하는 스킬

| 스킬 | 하는 일 |
|---|---|
| `exam-quizbank-html` | 학습 자료와 시험 공지로 오프라인에서 열리는 문제은행 HTML을 만듭니다 |

## 스킬 추가하기

스킬 하나는 `skills/<스킬 이름>/` 폴더 하나입니다.

- `SKILL.md`의 frontmatter에는 `name`과 `description`만 씁니다.
- `name`은 폴더 이름과 같아야 하고, 64자 이하로 소문자와 숫자를 하이픈으로 잇습니다.
- `description`은 1024자 이하로 씁니다.
- `references/`, `scripts/`, `assets/` 같은 보조 파일은 자유롭게 둡니다. 본문에서는 `<스킬폴더>/scripts/build.py`처럼 스킬 폴더 기준 경로로 가리킵니다.

PR을 올리면 형식 검사와 설치 테스트가 자동으로 실행됩니다. 로컬에서는 다음 명령으로 확인합니다.

```bash
uv run --locked pytest
```
