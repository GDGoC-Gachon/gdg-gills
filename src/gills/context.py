import re
from pathlib import Path

from gills.adapters import PREFIX, split_frontmatter

CONTEXT_FILES = {"claude": "CLAUDE.md", "codex": "AGENTS.md"}
INVOKE = {"claude": "/", "codex": "$"}
BEGIN = "<!-- BEGIN gills (managed) -->"
END = "<!-- END gills (managed) -->"
BLOCK = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)


def description(skill: Path) -> str:
    fields, _ = split_frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))
    lines = next((v for k, v in fields if k == "description"), ["description:"])
    value = [lines[0].split(":", 1)[1].strip()] + [l.strip() for l in lines[1:]]
    if value[0] in {">", "|", ">-", "|-"}:
        value = value[1:]
    return " ".join(v for v in value if v)


def render(skills: list[Path], agent: str) -> str:
    rows = [f"- `{INVOKE[agent]}{PREFIX}{s.name}`: {description(s)}" for s in skills]
    return "\n".join([
        BEGIN,
        "## gills 스킬",
        "",
        "gills가 관리하는 블록이다. 직접 고치지 말고 `gills init`을 다시 실행한다.",
        "",
        *rows,
        END,
    ])


def write_block(target: Path, agent: str, skills: list[Path]) -> Path:
    path = target / CONTEXT_FILES[agent]
    block = render(skills, agent)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if BLOCK.search(text):
        text = BLOCK.sub(lambda _: block, text, count=1)
    else:
        text = (text.rstrip("\n") + "\n\n" if text.strip() else "") + block + "\n"
    path.write_text(text, encoding="utf-8")
    return path
