import re
from pathlib import Path

from gills.adapters import PREFIX, split_frontmatter

CONTEXT_FILES = {"claude": "CLAUDE.md", "codex": "AGENTS.md"}
BEGIN = "<!-- BEGIN gills (managed) -->"
END = "<!-- END gills (managed) -->"
MARKER = re.compile(rf"^({re.escape(BEGIN)}|{re.escape(END)})(?=\r?$)", re.M)


def description(skill: Path) -> str:
    fields, _ = split_frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))
    lines = next((v for k, v in fields if k == "description"), ["description:"])
    value = [lines[0].split(":", 1)[1].strip()] + [l.strip() for l in lines[1:]]
    if value[0] in {">", "|", ">-", "|-"}:
        value = value[1:]
    text = " ".join(v for v in value if v)
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1]
    return text


# CLAUDE.md가 AGENTS.md로의 링크인 경우가 흔해서 블록 내용은 에이전트와 무관하게 같게 둔다.
def render(skills: list[Path]) -> str:
    rows = [f"- `{PREFIX}{s.name}`: {description(s)}" for s in skills]
    study_pointer = ["시험 준비 요청에서 과목 폴더 루트에 `agent.md`가 있으면 먼저 읽는다."] if any(
        skill.name == "setup" for skill in skills
    ) else []
    return "\n".join([
        BEGIN,
        "## gills 스킬",
        "",
        "gills가 관리하는 블록이다. 직접 고치지 말고 `gills init`을 다시 실행한다.",
        "호출: Claude Code는 `/<이름>`, Codex는 `$<이름>`.",
        *study_pointer,
        "",
        *rows,
        END,
    ])


def write_block(target: Path, agent: str, skills: list[Path]) -> Path:
    path = target / CONTEXT_FILES[agent]
    text = path.read_text(encoding="utf-8", newline="") if path.exists() else ""
    nl = "\r\n" if "\r\n" in text else "\n"
    block = render(skills).replace("\n", nl)
    markers = list(MARKER.finditer(text))
    if [m.group(1) for m in markers] == [BEGIN, END]:
        text = text[: markers[0].start()] + block + text[markers[1].end():]
    elif not markers:
        text = (text.rstrip("\r\n") + nl * 2 if text.strip() else "") + block + nl
    else:
        raise SystemExit(f"관리 블록 표지가 한 쌍이 아니다. 표지를 정리한 뒤 다시 실행한다: {path}")
    path.write_text(text, encoding="utf-8", newline="")
    return path
