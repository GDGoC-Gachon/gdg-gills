#!/usr/bin/env python3
"""과목 폴더 루트에 STUDY.md를 준비한다."""

import argparse
from pathlib import Path


def read_markdown(path):
    with path.open(encoding="utf-8", newline="") as file:
        return file.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="과목 폴더")
    parser.add_argument("--study-draft", type=Path, help="시험 정보와 기존 메모를 반영한 Markdown 초안")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("과목 폴더가 있어야 합니다.")

    study = args.workspace / "STUDY.md"
    try:
        draft = read_markdown(args.study_draft or study)
        if not draft.strip():
            parser.error("STUDY.md에 기록할 내용이 필요합니다.")

        if args.study_draft and (not study.exists() or read_markdown(study) != draft):
            # Path.write_text의 newline 인자는 Python 3.10부터라 macOS 기본 python3(3.9)에서 쓸 수 없다.
            with study.open("w", encoding="utf-8", newline="") as file:
                file.write(draft)
    except (OSError, UnicodeError) as exc:
        parser.exit(1, f"학습 문서를 준비하지 못했습니다 ({exc}).\n")

    print(study)


if __name__ == "__main__":
    main()
