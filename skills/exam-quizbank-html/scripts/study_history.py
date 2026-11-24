#!/usr/bin/env python3
"""피드백 JSON을 과목 폴더의 .study에 가져온다."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import unicodedata


def fingerprint(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def prepare(report):
    if not isinstance(report, dict) or report.get("kind") != "quizbank-feedback":
        raise ValueError("문제은행 피드백 JSON이 아닙니다.")
    version = report.get("version")
    if version not in (1, 2):
        raise ValueError("지원하는 피드백 버전은 1과 2입니다.")
    meta = report.get("meta")
    if not isinstance(meta, dict):
        raise ValueError("시험 정보가 필요합니다.")
    meta = {key: meta.get(key, "") for key in ("course", "exam", "date", "scope")}
    if not all(isinstance(value, str) for value in meta.values()):
        raise ValueError("시험 정보는 문자열이어야 합니다.")
    # 일시와 범위는 미정에서 확정되거나 표기가 바뀌므로 ID에 넣지 않고 기록마다 meta로 남긴다.
    exam_id = fingerprint(["".join(unicodedata.normalize("NFKC", meta[key]).split()).casefold()
                           for key in ("course", "exam")])

    latest = report.get("last_result")
    attempts = ([latest] if latest is not None else []) if version == 1 else report.get("attempts")
    if not isinstance(attempts, list) or any(not isinstance(attempt, dict) for attempt in attempts):
        raise ValueError("풀이 이력 형식이 올바르지 않습니다.")
    bank_id = report.get("bank_id") if version == 2 else None
    records = {}
    for attempt in attempts:
        attempt_id = attempt.get("attempt_id")
        record = {"meta": meta, **{key: value for key, value in attempt.items() if key != "meta"}}
        if attempt_id is None:
            attempt_id = "legacy-" + fingerprint(record)
        elif isinstance(attempt_id, str) and re.fullmatch(r"[a-f0-9]{32}", attempt_id):
            record["bank_id"] = bank_id
        else:
            raise ValueError("풀이 ID 형식이 올바르지 않습니다.")
        record["attempt_id"] = attempt_id
        path = Path("attempts", attempt_id + ".json")
        if path in records and records[path] != record:
            raise ValueError(f"풀이 ID가 다른 내용에 재사용됐습니다 ({attempt_id}).")
        records[path] = record

    note = report.get("feedback", "")
    if not isinstance(note, str):
        raise ValueError("피드백 메모는 문자열이어야 합니다.")
    noted_at = report.get("feedback_at")
    if noted_at is not None and not isinstance(noted_at, str):
        raise ValueError("메모 작성 시각은 문자열이어야 합니다.")
    if note.strip():
        record = {"meta": meta, "bank_id": bank_id, "feedback": note.strip()}
        # 메모를 고칠 때마다 새 기록이 생기므로, 읽는 쪽이 최신본을 고를 수 있게 작성 시각을 남긴다.
        if noted_at:
            record["feedback_at"] = noted_at
        records[Path("feedback", fingerprint(record) + ".json")] = record
    return exam_id, records


def write_record(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary_path = Path(temp.name)
    try:
        with temp:
            temp.write(text)
        try:
            try:
                os.link(temporary_path, path)
            except FileExistsError:
                raise
            except OSError:
                # exFAT, FAT처럼 하드 링크가 없는 저장소: 이름을 새 파일로만 잡은 뒤 완성된 임시 파일로 바꾼다.
                open(path, "x").close()
                os.replace(temporary_path, path)
        except FileExistsError:
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                # 쓰다 만 파일은 기록으로 보지 않고 완성된 내용으로 바꾼다.
                os.replace(temporary_path, path)
                return True
            if existing != record:
                raise ValueError(f"기존 이력과 내용이 다릅니다 ({path.name}).")
            return False
        return True
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def save_history(workspace, prepared):
    exam_id, records = prepared
    exam_dir = workspace / ".study" / "exams" / exam_id
    added = sum(write_record(exam_dir / path, record) for path, record in records.items())
    return exam_dir, added, len(records) - added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="과목 폴더")
    parser.add_argument("reports", type=Path, nargs="+", help="피드백 JSON 경로")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("과목 폴더가 있어야 합니다.")
    try:
        imports = [prepare(json.loads(source.read_text(encoding="utf-8-sig"))) for source in args.reports]
        for prepared in imports:
            exam_dir, added, existing = save_history(args.workspace, prepared)
            if added or existing:
                print(f"{exam_dir} (새 기록 {added}건, 기존 기록 {existing}건)")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"이력을 가져오지 못했습니다 ({exc}).\n")


if __name__ == "__main__":
    main()
