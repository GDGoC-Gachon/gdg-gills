import json
import re
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/exam-quizbank-html"
BANK = re.compile(r'<script id="bank" type="application/json">(.*?)</script>', re.S)


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SKILL / "scripts" / script), *args], capture_output=True, text=True)


def build(tmp_path: Path, edit) -> tuple[dict, Path]:
    bank = json.loads((SKILL / "assets/example-bank.json").read_text(encoding="utf-8"))
    edit(bank["questions"][0])
    source, out = tmp_path / "bank.json", tmp_path / "out.html"
    source.write_text(json.dumps(bank, ensure_ascii=False), encoding="utf-8")
    result = run("build.py", str(source), str(out), "--no-font")
    assert result.returncode == 0, result.stderr
    return bank, out


def test_html_tags_in_questions_survive_build(tmp_path):
    def edit(question):
        question["prompt"] = "<!-- 주석 --> 안의 <script>와 </script>, </SCRIPT> 중 태그를 닫는 것은?"

    bank, out = build(tmp_path, edit)
    blocks = BANK.findall(out.read_text(encoding="utf-8"))
    assert len(blocks) == 1 and "<" not in blocks[0]
    assert json.loads(blocks[0]) == bank
    assert run("verify.py", str(out)).returncode == 0


def test_verify_allows_urls_written_in_questions_only(tmp_path):
    def edit(question):
        question["source"] = "강의 노트 https://example.com/week2 p.18"

    _, out = build(tmp_path, edit)
    assert run("verify.py", str(out)).returncode == 0

    out.write_text(out.read_text(encoding="utf-8").replace("</body>", '<img src="https://example.com/x.png"></body>'), encoding="utf-8")
    result = run("verify.py", str(out))
    assert result.returncode == 1 and "외부 URL" in result.stdout
