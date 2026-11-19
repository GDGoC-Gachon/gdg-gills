import getpass
import json
import os
import shutil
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
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".gills-tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    os.replace(tmp, path)


def ignore_settings(target: Path) -> Path | None:
    git = shutil.which("git")
    if not git or run([git, "-C", str(target), "rev-parse", "--is-inside-work-tree"]).returncode != 0:
        return None
    if run([git, "-C", str(target), "check-ignore", "-q", SETTINGS.as_posix()]).returncode == 0:
        return None
    path = target / ".gitignore"
    text = path.read_text(encoding="utf-8", newline="") if path.exists() else ""
    nl = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith(("\n", "\r")):
        text += nl
    path.write_text(text + SETTINGS.as_posix() + nl, encoding="utf-8", newline="")
    return path


def setup_claude(target: Path, key: str) -> None:
    settings_path = target / SETTINGS
    config_path = claude_config()
    # 둘 다 먼저 읽어서, 하나라도 깨져 있으면 아무것도 쓰지 않고 끝낸다.
    settings = read_json(settings_path)
    config = read_json(config_path)

    env = settings.setdefault("env", {})
    if not isinstance(env, dict):
        raise SystemExit(f"env가 객체가 아니어서 고치지 않았다: {settings_path}")
    env["ANTHROPIC_API_KEY"] = key
    write_json(settings_path, settings)
    print(f"claude: 키 기록 {settings_path}")

    config["hasCompletedOnboarding"] = True
    responses = config.setdefault("customApiKeyResponses", {})
    if not isinstance(responses, dict):
        raise SystemExit(f"customApiKeyResponses가 객체가 아니어서 고치지 않았다: {config_path}")
    tail = key[-20:]
    approved = responses.setdefault("approved", [])
    if tail not in approved:
        approved.append(tail)
    if tail in responses.get("rejected", []):
        responses["rejected"] = [k for k in responses["rejected"] if k != tail]
    write_json(config_path, config)
    print(f"claude: 첫 실행 안내를 건너뛰고 이 키의 사용을 미리 승인했다 {config_path}")

    if ignored := ignore_settings(target):
        print(f"claude: git에 올라가지 않게 추가 {ignored}")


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
