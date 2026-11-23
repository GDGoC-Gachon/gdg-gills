#!/usr/bin/env python3
"""과목 폴더 루트에 STUDY.md와 agent.md를 준비한다."""

import argparse
from pathlib import Path


GUIDE = Path(__file__).resolve().parents[1] / "agent.md"


def read_markdown(path):
    with path.open(encoding="utf-8", newline="") as file:
        return file.read()


def merge_guide(existing, template):
    if not existing.strip():
        return template

    existing_lines = {line.strip() for line in existing.splitlines()}
    missing = [line for line in template.splitlines() if line.startswith("- ") and line not in existing_lines]
    if not missing:
        return existing

    newline = "\r\n" if "\r\n" in existing else "\n"
    separator = newline if existing.endswith(newline) else newline * 2
    return existing + separator + newline.join(["## 학습 작업 안내", "", *missing, ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="과목 폴더")
    parser.add_argument("--study-draft", type=Path, help="시험 정보와 기존 메모를 반영한 Markdown 초안")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("과목 폴더가 있어야 합니다.")

    study = args.workspace / "STUDY.md"
    guide = args.workspace / "agent.md"
    try:
        draft = read_markdown(args.study_draft or study)
        if not draft.strip():
            parser.error("STUDY.md에 기록할 내용이 필요합니다.")

        existing_guide = read_markdown(guide) if guide.exists() else ""
        updated_guide = merge_guide(existing_guide, read_markdown(GUIDE))
        if args.study_draft and (not study.exists() or read_markdown(study) != draft):
            study.write_text(draft, encoding="utf-8", newline="")
        if existing_guide != updated_guide:
            guide.write_text(updated_guide, encoding="utf-8", newline="")
    except (OSError, UnicodeError) as exc:
        parser.exit(1, f"학습 문서를 준비하지 못했습니다 ({exc}).\n")

    print(study)
    print(guide)


if __name__ == "__main__":
    main()
