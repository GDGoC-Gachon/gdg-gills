import re
import shutil
from pathlib import Path

PREFIX = "g-"
AGENT_DIRS = {
    "claude": Path(".claude/skills"),
    "codex": Path(".agents/skills"),
}
# 이 밖의 키가 있으면 Codex가 스킬을 목록에서 뺀다.
CODEX_KEYS = {"name", "description", "license", "allowed-tools", "metadata"}


def split_frontmatter(text: str) -> tuple[list[tuple[str, list[str]]], str]:
    _, frontmatter, body = text.split("---\n", 2)
    fields: list[tuple[str, list[str]]] = []
    for line in frontmatter.splitlines(keepends=True):
        key = re.match(r"([A-Za-z0-9_-]+):", line)
        if key:
            fields.append((key.group(1), [line]))
        elif fields:
            fields[-1][1].append(line)
    return fields, body


def rewrite_paths(body: str, agent: str, names: set[str]) -> str:
    def repl(m: re.Match) -> str:
        name = m.group(1)
        return f"{AGENT_DIRS[agent]}/{PREFIX}{name}/" if name in names else m.group(0)

    body = re.sub(r"\.claude/skills/([a-z0-9-]+)/", repl, body)
    if agent == "codex":
        body = body.replace(".claude/skills/", ".agents/skills/")
    return body


def transform(text: str, agent: str, names: set[str]) -> str:
    fields, body = split_frontmatter(text)
    lines: list[str] = []
    for key, value in fields:
        if key == "name":
            value = [f"name: {PREFIX}{value[0].split(':', 1)[1].strip()}\n"]
        elif agent == "codex" and key not in CODEX_KEYS:
            continue
        lines.extend(value)
    return "---\n" + "".join(lines) + "---\n" + rewrite_paths(body, agent, names)


def install(skill: Path, target: Path, agent: str, names: set[str]) -> Path:
    dest = target / AGENT_DIRS[agent] / f"{PREFIX}{skill.name}"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(skill, dest)
    skill_md = dest / "SKILL.md"
    skill_md.write_text(transform(skill_md.read_text(encoding="utf-8"), agent, names), encoding="utf-8")
    return dest
