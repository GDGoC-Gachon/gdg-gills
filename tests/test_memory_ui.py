"""exam-memory-html 화면 테스트. 빌드한 HTML을 브라우저로 열어 실제로 눌러 본다.

Playwright와 브라우저가 없으면 건너뛴다. 돌리는 법:
    uv run --locked --with playwright pytest -q tests/test_memory_ui.py
브라우저는 Playwright의 Chromium을 먼저 찾고, 없으면 설치된 Chrome이나 Edge를 쓴다.
"""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

SKILL = Path(__file__).resolve().parents[1] / "skills" / "exam-memory-html"
EXAMPLE = json.loads((SKILL / "assets" / "example-deck.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        last = None
        for channel in (None, "chrome", "msedge"):
            try:
                b = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
            except Exception as e:  # 브라우저가 설치되지 않은 경우
                last = e
                continue
            yield b
            b.close()
            return
        pytest.skip(f"브라우저가 없다: {last}")


def build(tmp_path, deck):
    src = tmp_path / "deck.json"
    src.write_text(json.dumps(deck, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "과목 암기.html"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(SKILL / "scripts" / "build.py"), str(src), "-o", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    v = subprocess.run([sys.executable, str(SKILL / "scripts" / "verify.py"), str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert v.returncode == 0, v.stdout + v.stderr
    return out


def open_page(browser, out, **context):
    ctx = browser.new_context(**context)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(out.as_uri())
    page.errors = errors
    return page


def tab(deck, tab_id):
    return next(t for t in deck["tabs"] if t["id"] == tab_id)


# ---------- 리뷰 지적 회귀 ----------

def test_cards_tab_without_decks_shows_its_cards(tmp_path, browser):
    deck = {"meta": {"course": "과목", "exam": "시험"}, "units": [],
            "tabs": [{"id": "c", "type": "cards", "label": "카드", "items": [
                {"q": "질문 하나", "a": "답 하나", "source": "자료 p.1"},
                {"q": "질문 둘", "a": "답 둘", "source": "자료 p.2"}]}]}
    page = open_page(browser, build(tmp_path, deck))
    assert page.locator("#t-c .card .cnt").inner_text() == "1 / 2"
    assert page.locator("#t-c .card .empty").count() == 0
    assert "질문" in page.locator("#t-c .card .q").inner_text()
    assert page.errors == []


@pytest.mark.parametrize("text", ["<!-- <script>", "</script><script>alert(1)</script>", "<!--", "a < b && c > d"])
def test_markup_in_items_does_not_break_the_page(tmp_path, browser, text):
    deck = copy.deepcopy(EXAMPLE)
    cards = tab(deck, "card")["items"]
    cards[5]["code"] = "printf(\"x\");\n" + text
    tab(deck, "trap")["items"][0]["text"] = "함정 " + text
    page = open_page(browser, build(tmp_path, deck))
    assert page.title() == "운영체제 예시 시험 암기"
    assert page.locator("nav button").count() == 5
    assert page.locator("#t-card .card .cnt").inner_text() == "1 / 5"
    page.locator("nav [data-t=trap]").click()
    assert text in page.locator("#t-trap li").first.inner_text()
    assert page.errors == []
