import getpass
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

from gills.adapters import AGENT_DIRS, PREFIX

SETTINGS = Path(".claude/settings.local.json")
INSTALL_HINT = {
    "claude": "Claude Code를 설치한 뒤 터미널을 새로 열고 다시 실행한다: https://docs.claude.com/en/docs/claude-code/setup",
    "codex": "Codex를 설치한 뒤 터미널을 새로 열고 다시 실행한다: https://developers.openai.com/codex/cli",
}
TEST_PROMPT = "Reply with exactly: OK"
TIMEOUT = 180


def has_skills(target: Path) -> bool:
    for agent_dir in AGENT_DIRS.values():
        root = target / agent_dir
        if root.is_dir() and any(p.name.startswith(PREFIX) for p in root.iterdir()):
            return True
    return False


def detect(key: str) -> str:
    if key.startswith("sk-ant-"):
        return "claude"
    if key.startswith("sk-"):
        return "codex"
    raise SystemExit("알 수 없는 키 형식이다. Anthropic 키(sk-ant-)나 OpenAI 키(sk-)를 입력한다.")


def run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)


def claude_config() -> Path:
    # Claude Code는 CLAUDE_CONFIG_DIR이 있으면 그 안의 .claude.json을 쓴다.
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(base) / ".claude.json" if base else Path.home() / ".claude.json"


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"JSON을 읽을 수 없어 고치지 않았다. 파일을 확인한 뒤 다시 실행한다: {path} ({e})")
    if not isinstance(data, dict):
        raise SystemExit(f"JSON 최상위가 객체가 아니어서 고치지 않았다: {path}")
    return data


def write_json(path: Path, data: dict) -> None:
    # 쓰다가 멈춰도 원래 파일이 깨지지 않게 임시 파일에 쓴 뒤 바꿔 끼운다.
    # 키가 들어가는 파일이므로 새로 만들 때는 본인만 읽게(0600) 하고, 이미 있던 파일의 권한은 그대로 둔다.
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
    tmp = path.with_name(path.name + ".gills-tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def git_repo(target: Path) -> str | None:
    git = shutil.which("git")
    if not git or run([git, "-C", str(target), "rev-parse", "--is-inside-work-tree"]).returncode != 0:
        return None
    return git


def is_tracked(git: str, target: Path) -> bool:
    # 이미 커밋된 파일은 .gitignore에 넣어도 계속 추적되어, 키를 적으면 다음 커밋에 실려 나간다.
    return run([git, "-C", str(target), "ls-files", "--error-unmatch", "--", SETTINGS.as_posix()]).returncode == 0


def ignore_settings(git: str, target: Path) -> Path | None:
    if run([git, "-C", str(target), "check-ignore", "-q", SETTINGS.as_posix()]).returncode == 0:
        return None
    path = target / ".gitignore"
    text = path.read_text(encoding="utf-8", newline="") if path.exists() else ""
    if SETTINGS.as_posix() in (line.strip() for line in text.splitlines()):
        return None
    nl = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith(("\n", "\r")):
        text += nl
    path.write_text(text + SETTINGS.as_posix() + nl, encoding="utf-8", newline="")
    return path


def setup_claude(target: Path, key: str) -> None:
    settings_path = target / SETTINGS
    config_path = claude_config()
    # 검사를 모두 마친 뒤에 쓴다. 하나라도 걸리면 아무것도 쓰지 않고 끝낸다.
    settings = read_json(settings_path)
    config = read_json(config_path)

    env = settings.setdefault("env", {})
    if not isinstance(env, dict):
        raise SystemExit(f"env가 객체가 아니어서 고치지 않았다: {settings_path}")
    responses = config.setdefault("customApiKeyResponses", {})
    if not isinstance(responses, dict):
        raise SystemExit(f"customApiKeyResponses가 객체가 아니어서 고치지 않았다: {config_path}")
    approved = responses.setdefault("approved", [])
    if not isinstance(approved, list) or not isinstance(responses.get("rejected", []), list):
        raise SystemExit(f"customApiKeyResponses의 approved, rejected가 배열이 아니어서 고치지 않았다: {config_path}")
    git = git_repo(target)
    if git and is_tracked(git, target):
        raise SystemExit(
            f"{SETTINGS.as_posix()}이 git에 이미 올라가 있어 키를 적지 않았다. 적으면 다음 커밋에 키가 실려 나간다.\n"
            f"이 폴더에서 git rm --cached {SETTINGS.as_posix()} 를 실행해 커밋한 뒤 다시 실행한다."
        )

    # 키보다 .gitignore를 먼저 쓴다. 도중에 멈춰도 키만 있고 무시 설정은 없는 상태가 생기지 않는다.
    if git and (ignored := ignore_settings(git, target)):
        print(f"claude: git에 올라가지 않게 추가 {ignored}")

    env["ANTHROPIC_API_KEY"] = key
    write_json(settings_path, settings)
    print(f"claude: 키 기록 {settings_path}")

    config["hasCompletedOnboarding"] = True
    tail = key[-20:]
    if tail not in approved:
        approved.append(tail)
    if tail in responses.get("rejected", []):
        responses["rejected"] = [k for k in responses["rejected"] if k != tail]
    write_json(config_path, config)
    print(f"claude: 첫 실행 안내를 건너뛰고 이 키의 사용을 미리 승인했다 {config_path}")


def setup_codex(exe: str, key: str, force: bool) -> None:
    status = run([exe, "login", "status"])
    output = (status.stdout + status.stderr).strip()
    # 로그인하지 않은 상태에서도 종료 코드가 1이라 문구로 먼저 판별한다.
    if "not logged in" in output.lower():
        logged_in = False
    elif status.returncode == 0:
        logged_in = True
    else:
        raise SystemExit(f"codex login status 실패:\n{output}")
    if logged_in and not force:
        raise SystemExit("Codex에 이미 로그인되어 있어 덮어쓰지 않았다. 바꾸려면 --force를 붙여 다시 실행한다.")
    result = run([exe, "login", "--with-api-key"], input=key + "\n")
    if result.returncode != 0:
        raise SystemExit(f"codex login 실패:\n{(result.stderr or result.stdout).strip()}")
    print("codex: 키 저장 (이 컴퓨터의 Codex 전체에 적용된다)")


def check(agent: str, exe: str, target: Path) -> bool:
    if agent == "claude":
        args = [exe, "-p", TEST_PROMPT, "--model", "haiku"]
    else:
        args = [exe, "exec", "--skip-git-repo-check", TEST_PROMPT]
    print(f"{agent}: 키가 동작하는지 시험 실행 중...")
    try:
        result = run(args, cwd=target, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        print(f"{agent}: 시험 실행이 {TIMEOUT}초 안에 끝나지 않았다")
        return False
    if result.returncode == 0:
        print(f"{agent}: 시험 실행 성공")
        return True
    lines = (result.stderr or result.stdout).strip().splitlines()
    print(f"{agent}: 시험 실행 실패\n" + "\n".join(lines[-10:]))
    return False


def bridge(target: Path, force: bool = False) -> None:
    if not has_skills(target):
        raise SystemExit(f"gills로 설치한 스킬이 없다: {target.resolve()}\n먼저 이 폴더에서 gills init을 실행한다.")
    key = getpass.getpass("받은 API 키를 붙여 넣고 Enter (화면에는 보이지 않는다): ").strip()
    agent = detect(key)
    exe = shutil.which(agent)
    if not exe:
        raise SystemExit(f"{agent} 명령을 찾을 수 없다. {INSTALL_HINT[agent]}")

    if agent == "claude":
        setup_claude(target, key)
    else:
        setup_codex(exe, key, force)

    if not check(agent, exe, target):
        raise SystemExit("키는 설정했지만 시험 실행에 실패했다. 키가 맞는지 운영진에게 확인한다.")
    if agent == "claude":
        print("이제 이 폴더에서 claude를 실행한다. 폴더 신뢰 화면이 나오면 \"Yes, I trust this folder\"를 고른다.")
    else:
        print("이제 이 폴더에서 codex를 실행한다.")
