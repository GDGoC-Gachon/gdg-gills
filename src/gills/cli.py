import argparse
from importlib.resources import files
from pathlib import Path

from gills.adapters import AGENT_DIRS, install, prune
from gills.bridge import bridge
from gills.context import write_block


def skills_root() -> Path:
    packaged = Path(str(files("gills") / "skills"))
    if packaged.is_dir():
        return packaged
    # editable 설치에는 force-include가 적용되지 않아 레포 루트의 skills/를 읽는다.
    return Path(__file__).resolve().parents[2] / "skills"


def parse_agents(value: str) -> list[str]:
    agents = [a.strip() for a in value.split(",") if a.strip()]
    unknown = [a for a in agents if a not in AGENT_DIRS]
    if unknown or not agents:
        raise argparse.ArgumentTypeError(
            f"지원하지 않는 에이전트: {', '.join(unknown) or value} (가능: {', '.join(AGENT_DIRS)})"
        )
    return agents


def init(target: Path, agents: list[str]) -> None:
    if not target.is_dir():
        raise SystemExit(f"대상 폴더가 없다: {target}")
    skills = sorted(p for p in skills_root().iterdir() if (p / "SKILL.md").is_file())
    if not skills:
        raise SystemExit(f"설치할 스킬이 없다: {skills_root()}")
    names = {s.name for s in skills}
    for agent in agents:
        for skill in skills:
            print(f"{agent}: {install(skill, target, agent, names)}")
        for path in prune(target, agent, names):
            print(f"{agent}: 제거 {path}")
        print(f"{agent}: 관리 블록 {write_block(target, agent, skills)}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="gills")
    sub = parser.add_subparsers(dest="command", required=True)
    p_init = sub.add_parser("init", help="대상 프로젝트에 스킬을 설치한다")
    p_init.add_argument("target", nargs="?", default=".", type=Path)
    p_init.add_argument("--agent", type=parse_agents, default=list(AGENT_DIRS))
    p_bridge = sub.add_parser("bridge", help="받은 API 키로 Claude Code나 Codex를 바로 쓰게 설정한다")
    p_bridge.add_argument("target", nargs="?", default=".", type=Path)
    p_bridge.add_argument("--force", action="store_true", help="Codex에 이미 로그인되어 있어도 덮어쓴다")
    args = parser.parse_args()
    if args.command == "bridge":
        bridge(args.target, args.force)
    else:
        init(args.target, args.agent)
