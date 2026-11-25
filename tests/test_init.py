import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from gills import cli
from gills.adapters import CODEX_KEYS, split_frontmatter
from gills.context import BEGIN

REAL = "exam-quizbank-html"


def make_skill(root: Path, name: str, extra: str = "", body: str = "본문\n") -> Path:
    skill = root / name
    (skill / "scripts").mkdir(parents=True)
    (skill / "scripts" / "run.py").write_text("print(1)\n", encoding="utf-8")
    (skill / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {name} 설명\n{extra}---\n{body}", encoding="utf-8")
    return skill


@pytest.fixture
def fake_skills(tmp_path_factory, monkeypatch):
    root = tmp_path_factory.mktemp("skills")
    monkeypatch.setattr(cli, "skills_root", lambda: root)
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def keys(skill_md: Path) -> set[str]:
    return {k for k, _ in split_frontmatter(skill_md.read_text(encoding="utf-8"))[0] if k}


def test_real_skill_installs_for_both_agents(tmp_path):
    source = snapshot(cli.skills_root() / REAL)
    source.pop("SKILL.md")
    cli.init(tmp_path, ["claude", "codex"])
    for agent_dir in (".claude/skills", ".agents/skills"):
        installed = snapshot(tmp_path / agent_dir / f"g-{REAL}")
        skill_md = installed.pop("SKILL.md").decode()
        assert f"\nname: g-{REAL}\n" in skill_md
        assert installed == source
    assert keys(tmp_path / f".agents/skills/g-{REAL}/SKILL.md") <= CODEX_KEYS


def test_installed_setup_script_writes_course_documents(tmp_path):
    cli.init(tmp_path, ["codex"])
    script = tmp_path / ".agents/skills/g-setup/scripts/setup_workspace.py"
    course = tmp_path / "자료 구조"
    course.mkdir()
    draft = tmp_path / "draft.md"
    draft.write_text("# 자료 구조\n\n- 시험: 중간고사\n", encoding="utf-8")

    command = [sys.executable, str(script), str(course)]
    subprocess.run([*command, "--study-draft", str(draft)], check=True)
    assert (course / "STUDY.md").read_bytes() == draft.read_bytes()

    subprocess.run(command, check=True)
    assert (course / "STUDY.md").read_bytes() == draft.read_bytes()
    assert [item.name for item in course.iterdir()] == ["STUDY.md"]


def test_codex_keeps_only_allowed_keys_and_rewrites_paths(tmp_path, fake_skills):
    body = "`.claude/skills/demo/scripts/run.py`\n`.claude/skills/other/x.md`\n"
    make_skill(fake_skills, "demo", extra="version: 1\n", body=body)
    cli.init(tmp_path, ["claude", "codex"])

    claude = (tmp_path / ".claude/skills/g-demo/SKILL.md").read_text(encoding="utf-8")
    codex = (tmp_path / ".agents/skills/g-demo/SKILL.md").read_text(encoding="utf-8")
    assert "version: 1" in claude
    assert "`.claude/skills/g-demo/scripts/run.py`" in claude
    assert "`.claude/skills/other/x.md`" in claude
    assert keys(tmp_path / ".agents/skills/g-demo/SKILL.md") <= CODEX_KEYS
    assert "`.agents/skills/g-demo/scripts/run.py`" in codex
    assert "`.agents/skills/other/x.md`" in codex


def test_rerun_changes_nothing(tmp_path, fake_skills):
    make_skill(fake_skills, "demo")
    (tmp_path / "CLAUDE.md").write_text("# 기존\n", encoding="utf-8")
    cli.init(tmp_path, ["claude", "codex"])
    before = snapshot(tmp_path)
    cli.init(tmp_path, ["claude", "codex"])
    assert snapshot(tmp_path) == before


def test_removed_skill_is_pruned_and_user_skill_kept(tmp_path, fake_skills):
    make_skill(fake_skills, "keep")
    old = make_skill(fake_skills, "old")
    cli.init(tmp_path, ["claude"])
    (tmp_path / ".claude/skills/mine").mkdir()

    shutil.rmtree(old)
    cli.init(tmp_path, ["claude"])

    assert sorted(p.name for p in (tmp_path / ".claude/skills").iterdir()) == ["g-keep", "mine"]


def test_context_block_is_replaced_and_outside_text_kept(tmp_path, fake_skills):
    make_skill(fake_skills, "demo")
    path = tmp_path / "AGENTS.md"
    path.write_text("# 위\n", encoding="utf-8")
    cli.init(tmp_path, ["codex"])

    path.write_text(path.read_text(encoding="utf-8").replace("demo 설명", "손으로 고침") + "아래\n", encoding="utf-8")
    cli.init(tmp_path, ["codex"])

    text = path.read_text(encoding="utf-8")
    assert text.startswith("# 위\n")
    assert text.endswith("아래\n")
    assert text.count(BEGIN) == 1
    assert "`g-demo`: demo 설명" in text


def test_linked_claude_md_gets_single_stable_block(tmp_path, fake_skills):
    make_skill(fake_skills, "demo")
    (tmp_path / "AGENTS.md").write_text("# 공용\n", encoding="utf-8")
    (tmp_path / "CLAUDE.md").symlink_to("AGENTS.md")
    cli.init(tmp_path, ["claude", "codex"])
    before = (tmp_path / "AGENTS.md").read_bytes()
    cli.init(tmp_path, ["claude", "codex"])

    assert (tmp_path / "CLAUDE.md").is_symlink()
    assert (tmp_path / "AGENTS.md").read_bytes() == before
    assert before.decode().count(BEGIN) == 1


def test_missing_target_is_rejected(tmp_path, fake_skills):
    make_skill(fake_skills, "demo")
    with pytest.raises(SystemExit):
        cli.init(tmp_path / "typo", ["claude"])
    assert not (tmp_path / "typo").exists()


def test_link_or_file_in_managed_slot_is_replaced(tmp_path, fake_skills):
    make_skill(fake_skills, "linked")
    make_skill(fake_skills, "filed")
    root = tmp_path / ".claude/skills"
    root.mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "mine.md").write_text("내 파일\n", encoding="utf-8")
    (root / "g-linked").symlink_to(elsewhere, target_is_directory=True)
    (root / "g-filed").write_text("파일\n", encoding="utf-8")

    cli.init(tmp_path, ["claude"])

    for name in ("g-linked", "g-filed"):
        assert not (root / name).is_symlink()
        assert (root / name / "SKILL.md").is_file()
    assert (elsewhere / "mine.md").read_text(encoding="utf-8") == "내 파일\n"
