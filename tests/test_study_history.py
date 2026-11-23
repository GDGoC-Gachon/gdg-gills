import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/exam-quizbank-html/scripts/study_history.py"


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
