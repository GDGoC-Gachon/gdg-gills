import re
from pathlib import Path

import pytest

from gills.adapters import split_frontmatter
from gills.context import description

SKILLS = Path(__file__).resolve().parents[1] / "skills"
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_DIRS = sorted(p for p in SKILLS.iterdir() if p.is_dir() and not p.name.startswith((".", "__")))


def test_skills_exist():
    assert SKILL_DIRS, f"{SKILLS}에 스킬이 없다"


@pytest.mark.parametrize("skill", SKILL_DIRS, ids=lambda p: p.name)
def test_skill_follows_canonical_format(skill):
    skill_md = skill / "SKILL.md"
    assert skill_md.is_file(), f"{skill.name}: SKILL.md가 없다"
    try:
        fields, _ = split_frontmatter(skill_md.read_text(encoding="utf-8"))
    except ValueError as e:
        pytest.fail(f"{skill.name}: {e}")

    keys = [k for k, _ in fields if k]
    assert sorted(keys) == ["description", "name"], f"{skill.name}: frontmatter 키는 name, description을 한 번씩만 쓴다. 현재 {keys}"
    name = dict(fields)["name"][0].split(":", 1)[1].strip()
    assert name == skill.name, f"{skill.name}: name({name})이 폴더명과 다르다"
    assert NAME.match(name) and len(name) <= 64, f"{skill.name}: name은 64자 이하 소문자, 숫자와 하이픈 하나씩으로 잇는다"
    desc = description(skill)
    assert desc and len(desc) <= 1024, f"{skill.name}: description은 1~1024자다. 현재 {len(desc)}자"
