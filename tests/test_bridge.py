import json
import os
import stat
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
    # 실제 git을 부르므로 테스트를 돌리는 사람의 전역 git 설정(전역 제외 파일 등)이 섞이지 않게 떼어 놓는다.
    empty = tmp_path / "gitconfig"
    empty.write_text("", encoding="utf-8")
    (tmp_path / "xdg").mkdir()
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "xdg"))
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


# ---------- 리뷰 지적 회귀 ----------

def test_git_runs_without_the_users_global_config(env):
    target, _, _, _, _ = env
    git_init(target)
    out = subprocess.run(["git", "-C", str(target), "config", "--global", "--list"], capture_output=True, text=True)
    assert out.stdout.strip() == ""
    excludes = subprocess.run(["git", "-C", str(target), "config", "core.excludesFile"], capture_output=True, text=True)
    assert excludes.stdout.strip() == ""


def test_claude_stops_when_settings_file_is_already_tracked(env):
    target, config, calls, _, key = env
    git_init(target)
    settings = target / br.SETTINGS
    settings.write_text('{"permissions": {}}', encoding="utf-8")
    subprocess.run(["git", "-C", str(target), "add", "-f", br.SETTINGS.as_posix()], check=True)
    key(CLAUDE_KEY)
    for _ in range(2):
        with pytest.raises(SystemExit, match="git rm --cached"):
            br.bridge(target)
    assert settings.read_text(encoding="utf-8") == '{"permissions": {}}'
    assert not config.exists()
    assert not (target / ".gitignore").exists()
    assert calls == []


def test_claude_tracked_file_works_after_untracking(env):
    target, _, _, _, key = env
    git_init(target)
    settings = target / br.SETTINGS
    settings.write_text("{}", encoding="utf-8")
    subprocess.run(["git", "-C", str(target), "add", "-f", br.SETTINGS.as_posix()], check=True)
    subprocess.run(["git", "-C", str(target), "rm", "-q", "--cached", br.SETTINGS.as_posix()], check=True)
    key(CLAUDE_KEY)
    br.bridge(target)
    assert json.loads(settings.read_text(encoding="utf-8"))["env"]["ANTHROPIC_API_KEY"] == CLAUDE_KEY
    assert (target / ".gitignore").read_text(encoding="utf-8") == ".claude/settings.local.json\n"
    status = subprocess.run(["git", "-C", str(target), "status", "--porcelain", "--", br.SETTINGS.as_posix()], capture_output=True, text=True)
    assert "??" not in status.stdout


def test_claude_gitignore_line_is_not_repeated_even_if_git_does_not_report_ignored(env, monkeypatch):
    target, _, _, _, key = env
    git_init(target)
    (target / ".gitignore").write_text(".claude/settings.local.json\n", encoding="utf-8")
    real = br.run

    def never_ignored(args, **kwargs):
        if "check-ignore" in args:
            return subprocess.CompletedProcess(args, 1, "", "")
        return real(args, **kwargs)

    monkeypatch.setattr(br, "run", never_ignored)
    key(CLAUDE_KEY)
    br.bridge(target)
    br.bridge(target)
    assert (target / ".gitignore").read_text(encoding="utf-8") == ".claude/settings.local.json\n"


@pytest.mark.parametrize("responses", [["x"], "x", {"approved": "x"}, {"rejected": "x"}])
def test_claude_writes_nothing_when_config_shape_is_wrong(env, responses):
    target, config, calls, _, key = env
    git_init(target)
    config.parent.mkdir(parents=True)
    before = json.dumps({"customApiKeyResponses": responses})
    config.write_text(before, encoding="utf-8")
    key(CLAUDE_KEY)
    with pytest.raises(SystemExit, match="customApiKeyResponses"):
        br.bridge(target)
    assert not (target / br.SETTINGS).exists()
    assert not (target / ".gitignore").exists()
    assert config.read_text(encoding="utf-8") == before
    assert calls == []


def test_claude_gitignore_is_written_before_the_key(env, monkeypatch):
    target, config, _, _, key = env
    git_init(target)

    def fail(path, data):
        raise OSError("디스크가 가득 찼다")

    monkeypatch.setattr(br, "write_json", fail)
    key(CLAUDE_KEY)
    with pytest.raises(OSError):
        br.bridge(target)
    assert (target / ".gitignore").read_text(encoding="utf-8") == ".claude/settings.local.json\n"
    assert not (target / br.SETTINGS).exists() and not config.exists()


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


@pytest.mark.skipif(os.name == "nt", reason="Windows에는 POSIX 파일 권한이 없다")
def test_claude_new_files_are_private_and_existing_modes_are_kept(env):
    target, config, _, _, key = env
    key(CLAUDE_KEY)
    br.bridge(target)
    assert mode(target / br.SETTINGS) == 0o600 and mode(config) == 0o600

    os.chmod(config, 0o600)
    os.chmod(target / br.SETTINGS, 0o640)
    br.bridge(target)
    assert mode(config) == 0o600 and mode(target / br.SETTINGS) == 0o640


@pytest.mark.skipif(os.name == "nt", reason="Windows에는 POSIX 파일 권한이 없다")
def test_write_json_does_not_reuse_a_stale_temp_file_with_loose_mode(tmp_path):
    path = tmp_path / "a.json"
    stale = tmp_path / "a.json.gills-tmp"
    stale.write_text("old", encoding="utf-8")
    os.chmod(stale, 0o666)
    br.write_json(path, {"k": 1})
    assert mode(path) == 0o600 and json.loads(path.read_text(encoding="utf-8")) == {"k": 1}
    assert not stale.exists()


def test_write_json_keeps_content_and_replaces_atomically(tmp_path):
    path = tmp_path / "dir" / "a.json"
    br.write_json(path, {"가": "나"})
    br.write_json(path, {"가": "다"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"가": "다"}
    assert [p.name for p in path.parent.iterdir()] == ["a.json"]
