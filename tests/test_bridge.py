import json
import subprocess
from pathlib import Path

import pytest

from gills import bridge as br

CLAUDE_KEY = "sk-ant-api03-" + "a" * 40 + "TAIL0123456789abcdef"
OPENAI_KEY = "sk-proj-" + "b" * 40


@pytest.fixture
def env(tmp_path, monkeypatch):
    target = tmp_path / "proj"
    (target / ".claude/skills/g-demo").mkdir(parents=True)
    home = tmp_path / "home"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    monkeypatch.setattr(br.shutil, "which", lambda name: "git" if name == "git" else f"/bin/{name}")
    calls: list[list[str]] = []
    state = {"status": "Not logged in", "check_rc": 0}

    def fake_run(args, **kwargs):
        if args[0] == "git":
            return subprocess.run(args, capture_output=True, text=True)
        calls.append([*args, kwargs.get("input")])
        if args[1:3] == ["login", "status"]:
            rc = 1 if state["status"] != "API key configured" and "Logged in" not in state["status"] else 0
            return subprocess.CompletedProcess(args, rc, state["status"], "")
        rc = state["check_rc"] if args[1] in ("-p", "exec") else 0
        return subprocess.CompletedProcess(args, rc, "OK", "Invalid API key" if rc else "")

    monkeypatch.setattr(br, "run", fake_run)

    def key(value):
        monkeypatch.setattr(br.getpass, "getpass", lambda prompt="": value)

    return target, home / ".claude.json", calls, state, key


def test_stops_before_key_prompt_without_skills(tmp_path, monkeypatch):
    def fail(prompt=""):
        raise AssertionError("키를 물으면 안 된다")

    monkeypatch.setattr(br.getpass, "getpass", fail)
    with pytest.raises(SystemExit, match="gills init"):
        br.bridge(tmp_path)


@pytest.mark.parametrize("value", ["", "abc", "AIza-google"])
def test_unknown_key_is_rejected(env, value):
    target, _, calls, _, key = env
    key(value)
    with pytest.raises(SystemExit, match="키 형식"):
        br.bridge(target)
    assert calls == []


def test_detect():
    assert br.detect(CLAUDE_KEY) == "claude"
    assert br.detect(OPENAI_KEY) == "codex"
    assert br.detect("sk-" + "c" * 20) == "codex"


def test_missing_agent_shows_install_hint(env, monkeypatch):
    target, config, _, _, key = env
    monkeypatch.setattr(br.shutil, "which", lambda name: None)
    key(CLAUDE_KEY)
    with pytest.raises(SystemExit, match="설치"):
        br.bridge(target)
    assert not (target / br.SETTINGS).exists()
    assert not config.exists()


def test_claude_writes_key_and_keeps_existing_content(env):
    target, config, calls, _, key = env
    (target / br.SETTINGS).write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]}, "env": {"FOO": "1"}}), encoding="utf-8")
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"numStartups": 3, "customApiKeyResponses": {"approved": ["old"], "rejected": [CLAUDE_KEY[-20:]]}}), encoding="utf-8")
    key(CLAUDE_KEY + "\n")

    br.bridge(target)

    settings = json.loads((target / br.SETTINGS).read_text(encoding="utf-8"))
    assert settings == {"permissions": {"allow": ["Bash(ls)"]}, "env": {"FOO": "1", "ANTHROPIC_API_KEY": CLAUDE_KEY}}
    data = json.loads(config.read_text(encoding="utf-8"))
    assert data["numStartups"] == 3
    assert data["hasCompletedOnboarding"] is True
    assert data["customApiKeyResponses"] == {"approved": ["old", CLAUDE_KEY[-20:]], "rejected": []}
    assert calls[-1][1] == "-p"


def test_claude_rerun_does_not_duplicate_approval(env):
    target, config, _, _, key = env
    key(CLAUDE_KEY)
    br.bridge(target)
    br.bridge(target)
    assert json.loads(config.read_text(encoding="utf-8"))["customApiKeyResponses"]["approved"] == [CLAUDE_KEY[-20:]]


def test_claude_broken_json_is_left_untouched(env):
    target, config, _, _, key = env
    config.parent.mkdir(parents=True)
    config.write_text("{broken", encoding="utf-8")
    key(CLAUDE_KEY)
    with pytest.raises(SystemExit, match="JSON"):
        br.bridge(target)
    assert config.read_text(encoding="utf-8") == "{broken"
    assert not (target / br.SETTINGS).exists()


def git_init(path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(path)], check=True)


def test_claude_settings_added_to_gitignore_once(env):
    target, _, _, _, key = env
    git_init(target)
    (target / ".gitignore").write_text("node_modules/", encoding="utf-8")
    key(CLAUDE_KEY)
    br.bridge(target)
    br.bridge(target)
    assert (target / ".gitignore").read_text(encoding="utf-8") == "node_modules/\n.claude/settings.local.json\n"


def test_claude_gitignore_untouched_when_already_ignored_or_not_repo(env):
    target, _, _, _, key = env
    key(CLAUDE_KEY)
    br.bridge(target)
    assert not (target / ".gitignore").exists()

    git_init(target)
    (target / ".gitignore").write_text(".claude/\n", encoding="utf-8")
    br.bridge(target)
    assert (target / ".gitignore").read_text(encoding="utf-8") == ".claude/\n"


def test_codex_logs_in_with_key_on_stdin(env):
    target, _, calls, _, key = env
    key(OPENAI_KEY)
    br.bridge(target)
    assert ["/bin/codex", "login", "--with-api-key", OPENAI_KEY + "\n"] in calls
    assert calls[-1][1] == "exec"


def test_codex_logged_in_needs_force(env):
    target, _, calls, state, key = env
    state["status"] = "Logged in using ChatGPT"
    key(OPENAI_KEY)
    with pytest.raises(SystemExit, match="--force"):
        br.bridge(target)
    assert not any("--with-api-key" in c for c in calls)

    br.bridge(target, force=True)
    assert any("--with-api-key" in c for c in calls)


def test_codex_status_error_stops_before_login(env):
    target, _, calls, state, key = env
    state["status"] = "Error loading configuration"
    key(OPENAI_KEY)
    with pytest.raises(SystemExit, match="login status"):
        br.bridge(target, force=True)
    assert not any("--with-api-key" in c for c in calls)


def test_failed_check_exits_nonzero(env):
    target, _, _, state, key = env
    state["check_rc"] = 1
    key(OPENAI_KEY)
    with pytest.raises(SystemExit, match="시험 실행"):
        br.bridge(target)
