<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.png">
  <img src=".github/assets/banner.png" alt="gdg-gills 배너" width="100%">
</picture>

# gdg-gills

GDGoC Gachon의 스킬을 프로젝트 단위로 Claude Code와 Codex에 설치합니다.
학습 자료를 오프라인 문제은행 HTML로 만들어 시험을 대비할 수 있습니다.

[![test](https://github.com/GDGoC-Gachon/gdg-gills/actions/workflows/test.yml/badge.svg)](https://github.com/GDGoC-Gachon/gdg-gills/actions/workflows/test.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![uv](https://img.shields.io/badge/uv-ready-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)

</div>

## 빠른 설치

설치에는 `git`과 `uv`가 필요합니다. 이 저장소는 비공개이므로 설치 명령을 실행하는 환경에서 저장소를 읽을 수 있도록 GitHub 인증이 되어 있어야 합니다. [uv 설치 방법](https://docs.astral.sh/uv/getting-started/installation/)

### AI 에이전트에 맡기기

스킬을 사용할 프로젝트에서 Claude Code나 Codex를 열고 아래 요청을 붙여넣습니다.

```text
https://github.com/GDGoC-Gachon/gdg-gills 의 README를 읽고 현재 프로젝트에 스킬을 설치해줘.
README의 설치 명령에 --agent 옵션을 붙여 지금 사용하는 에이전트에만 설치하고,
설치한 스킬 이름과 호출 방법을 알려줘.
```

에이전트 세션에서 비공개 README를 열 수 있으면 URL과 설치 요청만 전달하면 됩니다. 링크에 접근할 수 없으면 아래 명령을 복사해 에이전트에 직접 전달합니다. 명령 실행에도 GitHub 인증과 네트워크 접근이 필요합니다.

### 터미널에서 직접 설치하기

스킬을 사용할 프로젝트의 루트에서 실행합니다. 별도로 저장소를 클론할 필요는 없습니다.

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init
```

기본값은 Claude Code와 Codex 모두에 설치합니다. `--agent claude` 또는 `--agent codex`를 붙이면 지정한 에이전트에만 설치합니다. 쉼표로 여러 에이전트를 지정할 수 있습니다. 다른 프로젝트에 설치하려면 `gills init ../my-project`처럼 `init` 뒤에 대상 경로를 적습니다.

## 설치 확인

설치가 끝나면 프로젝트에 다음이 생깁니다.

| 에이전트 | 스킬 폴더 | 스킬 목록이 적히는 파일 | 문제은행 스킬 호출 |
|---|---|---|---|
| Claude Code | `.claude/skills/g-<스킬 이름>/` | `CLAUDE.md` | `/g-exam-quizbank-html` |
| Codex | `.agents/skills/g-<스킬 이름>/` | `AGENTS.md` | `$g-exam-quizbank-html` |

스킬이 보이지 않으면 에이전트 세션을 새로 엽니다.

## 제공하는 스킬

처음 시작할 때는 시험 공지와 자료를 준비하고 Claude Code에서 `/g-setup`, Codex에서 `$g-setup`을 사용합니다.
어떤 스킬을 먼저 쓸지 모르겠으면 Claude Code에서 `/g-ask`, Codex에서 `$g-ask`를 열고 “시험이 내일인데 뭐부터 공부할까?”처럼 묻습니다.

| 스킬 | 하는 일 |
|---|---|
| [`ask`](skills/ask/SKILL.md) | 시험 준비 상황에 맞는 학습 스킬과 다음 행동을 안내합니다 |
| [`setup`](skills/setup/SKILL.md) | 과목 폴더 루트에 시험 정보와 자료를 담은 `STUDY.md`, 학습 작업을 안내하는 `agent.md`를 준비합니다 |
| [`wait-what`](skills/wait-what/SKILL.md) | 공부 중 이해하기 어려웠던 대목을 자료의 용어로 다시 설명합니다 |

### [`exam-quizbank-html`](skills/exam-quizbank-html/SKILL.md)

학습 자료와 시험 공지를 첨부하고 다음처럼 요청합니다. 객관식, 빈칸, 단답형, OX 문항을 만들고 출처와 해설을 붙입니다. 결과물은 인터넷 없이 열 수 있는 HTML 파일 하나입니다.

> 첨부한 학습 자료와 시험 공지를 바탕으로 중간고사 대비 문제은행을 만들어줘. 공지에서 강조한 주제를 더 많이 출제하고, 문항마다 자료의 출처와 해설을 붙여줘.

스킬이 제공하는 로컬 주소에서 풀면 채점이 끝날 때마다 풀이가, 피드백 메모는 입력을 마칠 때 과목 폴더의 `.study/`에 자동 저장됩니다. 로컬 주소는 에이전트 세션이 켜 둔 동안에만 열립니다. HTML 파일을 직접 열어 풀었다면 **풀이 이력 JSON 저장**으로 기록과 메모를 옮길 수 있습니다. 이후 같은 과목 폴더에서 스킬을 호출하면 이력을 읽어 반복 오답을 새 문항과 해설에 반영합니다.

## 업데이트

설치 명령에 `--refresh`를 붙여 다시 실행합니다. uv에 남아 있는 이전 버전 대신 최신 스킬을 받습니다.

```bash
uvx --refresh --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init
```

특정 에이전트에만 설치했다면 업데이트할 때도 같은 `--agent` 옵션을 붙입니다.

특정 시점의 스킬로 고정하려면 URL 끝에 커밋 SHA를 붙입니다. 해당 커밋의 스킬 목록에 없는 관리 항목은 설치 과정에서 정리됩니다.

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills@<커밋 SHA> gills init
```

## 주의할 점

- 스킬 폴더 안에서 `g-`로 시작하는 항목은 gills가 관리합니다. 설치할 때마다 현재 제공 목록에 없는 `g-` 항목(폴더, 파일, 링크)을 지우므로, 직접 만든 스킬에는 `g-`를 붙이지 않습니다.
- `CLAUDE.md`와 `AGENTS.md`에서 `<!-- BEGIN gills (managed) -->`부터 `<!-- END gills (managed) -->`까지는 설치할 때마다 새로 쓰입니다. 직접 쓰는 내용은 이 블록 밖에 둡니다.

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
