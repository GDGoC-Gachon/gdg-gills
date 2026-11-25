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
FRONTMATTER = re.compile(r"\A---\n(.*?)^---\n(.*)\Z", re.M | re.S)


def split_frontmatter(text: str) -> tuple[list[tuple[str, list[str]]], str]:
    m = FRONTMATTER.match(text)
    if not m:
        raise ValueError("SKILL.md가 '---' frontmatter로 시작하지 않는다")
    fields: list[tuple[str, list[str]]] = [("", [])]
    for line in m.group(1).splitlines(keepends=True):
        key = re.match(r"([A-Za-z0-9_-]+):", line)
        if key:
            fields.append((key.group(1), [line]))
        else:
            fields[-1][1].append(line)
    return fields, m.group(2)


def rewrite_paths(body: str, agent: str, names: set[str]) -> str:
    def repl(m: re.Match) -> str:
        name = m.group(1)
        # as_posix: Windows에서 str(Path)는 역슬래시를 써서 본문 경로가 섞인다.
        return f"{AGENT_DIRS[agent].as_posix()}/{PREFIX}{name}" if name in names else m.group(0)

    body = re.sub(r"\.claude/skills/([a-z0-9-]+)(?![a-z0-9-])", repl, body)
    if agent == "codex":
        body = body.replace(".claude/skills/", ".agents/skills/")
    return body


def transform(text: str, name: str, agent: str, names: set[str]) -> str:
    fields, body = split_frontmatter(text)
    lines: list[str] = []
    for key, value in fields:
        if key == "name":
            value = [f"name: {PREFIX}{name}\n"]
        elif agent == "codex" and key and key not in CODEX_KEYS:
            continue
        lines.extend(value)
    return "---\n" + "".join(lines) + "---\n" + rewrite_paths(body, agent, names)


def install(skill: Path, target: Path, agent: str, names: set[str]) -> Path:
    # 기존 설치본을 지우기 전에 변환해서, 정본이 잘못돼도 기존 설치본은 남게 한다.
    skill_md = transform((skill / "SKILL.md").read_text(encoding="utf-8"), skill.name, agent, names)
    dest = target / AGENT_DIRS[agent] / f"{PREFIX}{skill.name}"
    # g- 항목은 gills가 관리하므로 링크나 파일이 자리를 차지하고 있어도 폴더로 바꿔 놓는다.
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(skill, dest)
    # newline="": Windows에서도 정본과 같은 LF로 쓴다(기본값은 CRLF로 바꾼다).
    (dest / "SKILL.md").write_text(skill_md, encoding="utf-8", newline="")
    return dest


def prune(target: Path, agent: str, names: set[str]) -> list[Path]:
    root = target / AGENT_DIRS[agent]
    # 링크된 폴더는 다른 프로젝트와 공유될 수 있어 정리하지 않는다.
    if root.is_symlink() or not root.is_dir():
        return []
    stale = [p for p in root.iterdir() if p.name.startswith(PREFIX) and p.name[len(PREFIX):] not in names]
    for p in stale:
        if p.is_symlink() or not p.is_dir():
            p.unlink()
        else:
            shutil.rmtree(p)
    return stale
