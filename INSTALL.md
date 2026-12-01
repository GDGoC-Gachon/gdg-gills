# gdg-gills 설치 안내 (에이전트용)

저장소를 클론하지 않고 아래 명령만 실행한다. 이 문서 외에 저장소의 다른 파일을 읽거나 내려받을 필요가 없다.

## 1. git과 uv 확인

`git --version`이 동작하지 않으면 git을 설치해 달라고 알리고 멈춘다.

`uvx --version`이 동작하지 않으면 사용자에게 uv를 설치해도 되는지 묻는다. 거절하면 [uv 설치 방법](https://docs.astral.sh/uv/getting-started/installation/)을 알려 주고 멈춘다. 승인하면 공식 명령으로 설치한다.

macOS, Linux:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

설치 뒤에도 `uvx`를 찾지 못하면 아래 2단계의 `uvx`를 `~/.local/bin/uvx`(Windows는 `%USERPROFILE%\.local\bin\uvx.exe`)로 바꿔 실행한다.

## 2. 설치

사용자의 프로젝트 루트(지금 작업 중인 폴더)에서 실행한다. `--agent`에는 지금 이 명령을 실행하는 에이전트를 적는다.

Claude Code:

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init --agent claude
```

Codex:

```bash
uvx --from git+https://github.com/GDGoC-Gachon/gdg-gills gills init --agent codex
```

- 사용자가 두 에이전트 모두에 설치해 달라고 하면 `--agent claude,codex`를 쓴다.
- Claude Code나 Codex가 아니면 사용자에게 어느 쪽에 설치할지 묻는다. 다른 값은 지원하지 않는다.
- 명령이 실패하면 오류 출력을 사용자에게 보여 주고 멈춘다. 클론이나 `pip install` 같은 다른 방법으로 우회하지 않는다.

## 3. 결과 알리기

명령은 설치한 스킬마다 `<에이전트>: <스킬 폴더 경로>` 줄을 출력한다. 경로의 마지막 폴더 이름(`g-`로 시작)이 설치된 스킬이다. `제거`나 `관리 블록`이 들어간 줄은 설치된 스킬이 아니므로 빼고, 남은 이름을 모아 사용자에게 알린다.

- 호출 방법: Claude Code는 `/<폴더 이름>`, Codex는 `$<폴더 이름>` (예: `/g-ask`, `$g-ask`)
- 처음이라면 `/g-setup`(Codex는 `$g-setup`)부터, 무엇을 쓸지 모르겠으면 `/g-ask`(Codex는 `$g-ask`)를 권한다.
- 스킬이 목록에 보이지 않으면 에이전트 세션을 새로 열라고 안내한다.
