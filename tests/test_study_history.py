import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/exam-quizbank-html/scripts"
SCRIPT = SCRIPTS / "study_history.py"


def import_report(workspace: Path, name: str, attempt_id: str, **meta: str) -> None:
    report = {
        "kind": "quizbank-feedback",
        "version": 2,
        "meta": meta,
        "bank_id": "abc",
        "attempts": [{"attempt_id": attempt_id, "mode": "study"}],
        "last_result": None,
        "feedback": "",
    }
    source = workspace / name
    source.write_text(json.dumps(report), encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT), str(workspace), str(source)], check=True)


def test_exam_folder_survives_date_and_scope_changes(tmp_path):
    import_report(tmp_path, "a.json", "a" * 32, course="자료 구조", exam="중간고사", date="미정", scope="1~5주차")
    import_report(tmp_path, "b.json", "b" * 32, course="자료구조", exam="중간 고사", date="2026-10-20 10:00", scope="1~7주차")
    import_report(tmp_path, "c.json", "c" * 32, course="자료구조", exam="기말고사", date="2026-12-15")

    exams = {p.name: sorted(a.stem for a in p.glob("attempts/*.json")) for p in (tmp_path / ".study/exams").iterdir()}
    assert sorted(exams.values()) == [["a" * 32, "b" * 32], ["c" * 32]]
    dates = {json.loads(p.read_text(encoding="utf-8"))["meta"]["date"] for p in tmp_path.glob(".study/exams/*/attempts/*.json")}
    assert dates == {"미정", "2026-10-20 10:00", "2026-12-15"}


def test_edited_notes_keep_their_time(tmp_path):
    for name, note, at in (("a.json", "계산 문제를 늘려 줘.", "2026-10-01T01:00:00.000Z"),
                           ("b.json", "계산 문제를 늘려 줘.", "2026-10-01T01:00:00.000Z"),
                           ("c.json", "계산 문제와 단위 변환을 늘려 줘.", "2026-10-02T01:00:00.000Z")):
        report = {"kind": "quizbank-feedback", "version": 2, "meta": {"course": "자료구조", "exam": "중간고사"},
                  "bank_id": "abc", "attempts": [], "last_result": None, "feedback": note, "feedback_at": at}
        (tmp_path / name).write_text(json.dumps(report), encoding="utf-8")
        subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), str(tmp_path / name)], check=True)

    notes = [json.loads(p.read_text(encoding="utf-8")) for p in tmp_path.glob(".study/exams/*/feedback/*.json")]
    assert len(notes) == 2
    assert max(notes, key=lambda n: n["feedback_at"])["feedback"] == "계산 문제와 단위 변환을 늘려 줘."


def test_records_are_saved_where_hard_links_are_unsupported(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("study_history", SCRIPT)
    study_history = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study_history)

    def no_link(source, target):
        raise OSError(45, "Operation not supported")

    monkeypatch.setattr(study_history.os, "link", no_link)
    path = tmp_path / "attempts" / "a.json"

    assert study_history.write_record(path, {"mode": "study"}) is True
    assert study_history.write_record(path, {"mode": "study"}) is False
    with pytest.raises(ValueError):
        study_history.write_record(path, {"mode": "exam"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"mode": "study"}
    assert [item.name for item in path.parent.iterdir()] == ["a.json"]

    path.write_text("", encoding="utf-8")
    assert study_history.write_record(path, {"mode": "study"}) is True
    assert json.loads(path.read_text(encoding="utf-8")) == {"mode": "study"}
    assert [item.name for item in path.parent.iterdir()] == ["a.json"]


def test_verify_rejects_exam_info_that_auto_save_would_refuse(tmp_path):
    bank = json.loads((SCRIPTS.parent / "assets/example-bank.json").read_text(encoding="utf-8"))
    bank["meta"]["date"] = 20261020
    source, page = tmp_path / "bank.json", tmp_path / "bank.html"
    source.write_text(json.dumps(bank, ensure_ascii=False), encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPTS / "build.py"), str(source), str(page)], check=True)

    result = subprocess.run([sys.executable, str(SCRIPTS / "verify.py"), str(page)],
                            capture_output=True, text=True, encoding="utf-8")

    assert result.returncode == 1
    assert "meta.date" in result.stdout
