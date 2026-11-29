import copy
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "exam-memory-html"
EXAMPLE = json.loads((SKILL / "assets" / "example-deck.json").read_text(encoding="utf-8"))


def run(script, *args):
    # Windows 콘솔 인코딩(cp949)에 기대지 않게 출력 인코딩을 고정한다
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(SKILL / "scripts" / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)


def build(tmp_path, deck, *parts):
    src = tmp_path / "deck.json"
    src.write_text(json.dumps(deck, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "과목 암기.html"
    paths = []
    for i, part in enumerate(parts):
        p = tmp_path / f"unit-{i}.json"
        p.write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
        paths.append(p)
    r = run("build.py", src, *paths, "-o", out)
    return r, out


def verify(tmp_path, deck, *parts):
    r, out = build(tmp_path, deck, *parts)
    assert r.returncode == 0, r.stdout + r.stderr
    return run("verify.py", out)


def embedded(out):
    m = re.search(r'<script id="deck" type="application/json">(.*?)</script>', out.read_text(encoding="utf-8"), re.S)
    return json.loads(m.group(1))


def tab(deck, tab_id):
    return next(t for t in deck["tabs"] if t["id"] == tab_id)


def test_example_builds_and_verifies(tmp_path):
    r = verify(tmp_path, EXAMPLE)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout


def test_shipped_example_html_matches_example_deck():
    assert embedded(SKILL / "assets" / "example.html") == EXAMPLE


def test_output_is_one_offline_file(tmp_path):
    r, out = build(tmp_path, EXAMPLE)
    assert r.returncode == 0
    html = out.read_text(encoding="utf-8")
    assert not re.search(r'(?:src|href)\s*=\s*["\']?https?://', html)
    assert "<title>운영체제 예시 시험 암기</title>" in html


def test_parts_are_appended_to_tabs(tmp_path):
    deck = copy.deepcopy(EXAMPLE)
    moved = {t["id"]: t.pop("items") for t in deck["tabs"]}
    r, out = build(tmp_path, deck, moved)
    assert r.returncode == 0, r.stdout + r.stderr
    assert embedded(out) == EXAMPLE


def test_part_with_unknown_tab_is_rejected(tmp_path):
    r, _ = build(tmp_path, EXAMPLE, {"nope": []})
    assert r.returncode != 0
    assert "nope" in r.stdout + r.stderr


def test_script_close_tag_in_data_cannot_break_the_page(tmp_path):
    deck = copy.deepcopy(EXAMPLE)
    tab(deck, "trap")["items"][0]["text"] = "끝 </script><script>alert(1)</script>"
    r, out = build(tmp_path, deck)
    assert r.returncode == 0
    assert embedded(out)["tabs"][-1]["items"][0]["text"].startswith("끝 </script>")
    assert out.read_text(encoding="utf-8").count("</script>") == 2


def test_tabs_in_code_become_spaces(tmp_path):
    deck = copy.deepcopy(EXAMPLE)
    tab(deck, "card")["items"][5]["code"] = "if (a)\n\tb();"
    _, out = build(tmp_path, deck)
    assert tab(embedded(out), "card")["items"][5]["code"] == "if (a)\n    b();"


def broken(change):
    deck = copy.deepcopy(EXAMPLE)
    change(deck)
    return deck


BROKEN = {
    "source 없음": lambda d: tab(d, "card")["items"][0].pop("source"),
    "없는 단원": lambda d: tab(d, "table")["items"][0].update(unit="99"),
    "모르는 type": lambda d: d["tabs"][0].update(type="quiz"),
    "탭 id 중복": lambda d: d["tabs"][1].update(id="card"),
    "행 길이": lambda d: tab(d, "table")["items"][0]["rows"][0].pop(),
    "질문 중복": lambda d: tab(d, "card")["items"].append(dict(tab(d, "card")["items"][0])),
    "없는 묶음": lambda d: tab(d, "card")["items"][0].update(deck="none"),
    "from 대상 없음": lambda d: tab(d, "card")["decks"][2].update({"from": "none"}),
    "4지선다 보기 부족": lambda d: tab(d, "term").update(items=tab(d, "term")["items"][:3]),
    "펼칠 내용 없음": lambda d: tab(d, "essay")["items"].__setitem__(0, {"unit": "6", "title": "문제", "source": "자료"}),
    "굵게 표시": lambda d: tab(d, "card")["items"][0].update(q="**굵게** 쓴 질문은?"),
    "가운뎃점": lambda d: tab(d, "trap")["items"][0].update(text="가\u00b7나"),
    "em dash": lambda d: tab(d, "trap")["items"][0].update(text="가 \u2014 나"),
    "course 없음": lambda d: d["meta"].pop("course"),
}


@pytest.mark.parametrize("name", BROKEN)
def test_verify_rejects(tmp_path, name):
    r = verify(tmp_path, broken(BROKEN[name]))
    assert r.returncode == 1, f"{name}: 통과하면 안 된다\n{r.stdout}"
    assert "ERRORS" in r.stdout


def test_verify_warns_but_passes_on_yes_no_cards_and_missing_star(tmp_path):
    deck = copy.deepcopy(EXAMPLE)
    for it in tab(deck, "card")["items"]:
        it.pop("star", None)
    tab(deck, "card")["items"][0]["a"] = "아니요"
    r = verify(tmp_path, deck)
    assert r.returncode == 0, r.stdout
    assert "아니요로 답하는 카드 1장" in r.stdout
    assert "star가 하나도 없음" in r.stdout


def test_scripts_do_not_crash_on_a_console_that_cannot_print_the_text(tmp_path):
    deck = copy.deepcopy(EXAMPLE)
    deck["meta"]["course"] = "수학 ⋅ ᵢ ≈"
    r, out = build(tmp_path, deck)
    assert r.returncode == 0
    env = {**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONUTF8": "0"}
    for script, args in (("build.py", [tmp_path / "deck.json", "-o", out]), ("verify.py", [out])):
        p = subprocess.run([sys.executable, str(SKILL / "scripts" / script), *map(str, args)], capture_output=True, env=env)
        assert p.returncode == 0, p.stderr.decode("ascii", "replace")


def test_template_has_no_banned_characters():
    for path in [SKILL / "SKILL.md", *SKILL.glob("references/*.md"), *SKILL.glob("assets/*"), *SKILL.glob("scripts/*.py")]:
        text = path.read_text(encoding="utf-8")
        assert not re.search("[\u2014\u2015\u00b7\u318d\u30fb]", text), path.name


def deck_block(out):
    return re.search(r'<script id="deck" type="application/json">(.*?)</script>', out.read_text(encoding="utf-8"), re.S).group(1)


@pytest.mark.parametrize("text", ["<!-- <script>", "</script>", "a < b"])
def test_build_escapes_every_less_than_sign(tmp_path, text):
    deck = copy.deepcopy(EXAMPLE)
    tab(deck, "card")["items"][5]["code"] = "x;\n" + text
    r, out = build(tmp_path, deck)
    assert r.returncode == 0
    assert "<" not in deck_block(out)
    assert tab(embedded(out), "card")["items"][5]["code"] == "x;\n" + text
    assert run("verify.py", out).returncode == 0


def test_verify_rejects_a_hand_edited_block_with_a_raw_less_than_sign(tmp_path):
    r, out = build(tmp_path, EXAMPLE)
    page = out.read_text(encoding="utf-8")
    out.write_text(page.replace("FCFS", "F<CFS", 1), encoding="utf-8")
    v = run("verify.py", out)
    assert v.returncode == 1 and "이스케이프 안 된 <" in v.stdout
