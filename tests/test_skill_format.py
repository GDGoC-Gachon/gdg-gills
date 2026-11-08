import re
from pathlib import Path

import pytest

from gills.adapters import split_frontmatter

SKILLS = Path(__file__).resolve().parents[1] / "skills"
NAME = re.compile(r"^[a-z0-9-]+$")


@pytest.mark.parametrize("skill", sorted(p for p in SKILLS.iterdir() if p.is_dir()), ids=lambda p: p.name)
def test_skill_follows_canonical_format(skill):
    skill_md = skill / "SKILL.md"
    assert skill_md.is_file(), f"{skill.name}: SKILL.md가 없다"
    try:
        fields, _ = split_frontmatter(skill_md.read_text(encoding="utf-8"))
    except ValueError as e:
        pytest.fail(f"{skill.name}: {e}")

    values = {k: "".join(v).split(":", 1)[1].strip() for k, v in fields if k}
    assert set(values) == {"name", "description"}, f"{skill.name}: frontmatter 키는 name, description만 쓴다. 현재 {sorted(values)}"
    assert values["name"] == skill.name, f"{skill.name}: name({values['name']})이 폴더명과 다르다"
    assert NAME.match(values["name"]), f"{skill.name}: name은 소문자, 숫자, 하이픈만 쓴다"
    assert values["description"], f"{skill.name}: description이 비었다"
