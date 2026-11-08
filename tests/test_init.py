import shutil
from pathlib import Path

import pytest

from gills import cli
from gills.adapters import CODEX_KEYS, split_frontmatter
from gills.context import BEGIN

REAL = "exam-quizbank-html"


def make_skill(root: Path, name: str, extra: str = "", body: str = "본문\n") -> Path:
    skill = root / name
    (skill / "scripts").mkdir(parents=True)
    (skill / "scripts" / "run.py").write_text("print(1)\n")
    (skill / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {name} 설명\n{extra}---\n{body}")
    return skill


@pytest.fixture
def fake_skills(tmp_path, monkeypatch):
    root = tmp_path / "skills"
    root.mkdir()
    monkeypatch.setattr(cli, "skills_root", lambda: root)
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_real_skill_installs_for_both_agents(tmp_path):
    cli.init(tmp_path, ["claude", "codex"])
    for agent_dir in (".claude/skills", ".agents/skills"):
        dest = tmp_path / agent_dir / f"g-{REAL}"
        fields, _ = split_frontmatter((dest / "SKILL.md").read_text(encoding="utf-8"))
        assert dict(fields)["name"] == [f"name: g-{REAL}\n"]
        source = cli.skills_root() / REAL
        assert snapshot(dest).keys() == snapshot(source).keys()


def test_codex_keeps_only_allowed_keys_and_rewrites_paths(tmp_path, fake_skills):
    make_skill(fake_skills, "demo", extra="version: 1\n", body="`.claude/skills/demo/scripts/run.py`\n")
    cli.init(tmp_path, ["claude", "codex"])

    claude = (tmp_path / ".claude/skills/g-demo/SKILL.md").read_text()
    codex = (tmp_path / ".agents/skills/g-demo/SKILL.md").read_text()
    assert "version: 1" in claude
    assert "`.claude/skills/g-demo/scripts/run.py`" in claude
    assert {k for k, _ in split_frontmatter(codex)[0] if k} <= CODEX_KEYS
    assert "`.agents/skills/g-demo/scripts/run.py`" in codex


def test_rerun_changes_nothing(tmp_path, fake_skills):
    make_skill(fake_skills, "demo")
    (tmp_path / "CLAUDE.md").write_text("# 기존\n")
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
    (tmp_path / "AGENTS.md").write_text("# 위\n")
    cli.init(tmp_path, ["codex"])

    path = tmp_path / "AGENTS.md"
    path.write_text(path.read_text().replace("demo 설명", "손으로 고침") + "아래\n")
    cli.init(tmp_path, ["codex"])

    text = path.read_text()
    assert text.startswith("# 위\n")
    assert text.endswith("아래\n")
    assert text.count(BEGIN) == 1
    assert "`g-demo`: demo 설명" in text
