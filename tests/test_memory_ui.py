"""exam-memory-html 화면 테스트. 빌드한 HTML을 브라우저로 열어 실제로 눌러 본다.

Playwright와 브라우저가 없으면 건너뛴다. 돌리는 법:
    uv run --locked --with playwright pytest -q tests/test_memory_ui.py
브라우저는 Playwright의 Chromium을 먼저 찾고, 없으면 설치된 Chrome이나 Edge를 쓴다.

휴대폰 테스트는 Playwright의 기기 설정(Pixel 7: 화면 412x915, 터치, 모바일 UA)으로 연다.
Chromium 엔진의 흉내이므로 실제 기기의 브라우저나 iOS Safari를 대신하지 않는다.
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
DEVICES = {}
PHONE = "Pixel 7"


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        DEVICES.update(p.devices)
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


def open_page(browser, out, ctx=None, **context):
    ctx = ctx or browser.new_context(**context)
    # 카드는 섞여 나온다. 테스트가 같은 순서를 보도록 난수를 고정한다
    ctx.add_init_script("Math.random = function () { return 0.5 }")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(out.as_uri())
    page.errors = errors
    return page


@pytest.fixture
def example(tmp_path):
    return build(tmp_path, EXAMPLE)


@pytest.fixture
def desktop(browser, example):
    page = open_page(browser, example, viewport={"width": 1280, "height": 800})
    yield page
    assert page.errors == []
    page.context.close()


@pytest.fixture
def phone(browser, example):
    page = open_page(browser, example, **DEVICES[PHONE])
    yield page
    assert page.errors == []
    page.context.close()


def tab(deck, tab_id):
    return next(t for t in deck["tabs"] if t["id"] == tab_id)


def count(page, tab_id="card"):
    return page.locator(f"#t-{tab_id} .card .cnt").inner_text()


def chip(page, tab_id, text):
    return page.locator(f"#t-{tab_id} .chip", has_text=text)


def saved(page):
    return page.evaluate("Object.keys(JSON.parse(localStorage.getItem(Object.keys(localStorage)[0]) || '{}')).length")


def no_sideways_scroll(page):
    # 휴대폰 브라우저는 내용이 넘치면 화면을 축소해 window.innerWidth가 따라 커진다.
    # 그래서 화면 폭이 아니라 배치 기준 폭(clientWidth)과 견주고, 축소되지 않았는지도 본다.
    return page.evaluate("""() => {
      const d = document.documentElement;
      return d.scrollWidth <= d.clientWidth && window.innerWidth <= d.clientWidth + 1;
    }""")


def scrolls_inside(box):
    """내용이 틀보다 넓고, 잘리지 않고 틀 안에서 옆으로 밀린다."""
    return box.evaluate("""e => {
      if (e.scrollWidth <= e.clientWidth) return false;
      e.scrollLeft = 40;
      const moved = e.scrollLeft > 0;
      e.scrollLeft = 0;
      return moved;
    }""")


SWIPE = """(dx) => {
  const el = document.querySelector('#t-card .card'), r = el.getBoundingClientRect();
  const at = (x) => new Touch({identifier: 1, target: el, clientX: x, clientY: r.top + 40});
  const x0 = r.left + r.width / 2;
  el.dispatchEvent(new TouchEvent('touchstart', {touches: [at(x0)], changedTouches: [at(x0)], bubbles: true}));
  el.dispatchEvent(new TouchEvent('touchend', {touches: [], changedTouches: [at(x0 + dx)], bubbles: true}));
}"""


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


# ---------- 데스크톱 ----------

def test_desktop_flip_answer_and_grade(desktop):
    page = desktop
    card = page.locator("#t-card .card")
    assert count(page) == "1 / 5" and card.locator(".ans").count() == 0
    card.click()
    assert card.locator(".ans b").inner_text() != ""
    first = card.locator(".q").inner_text()
    page.locator("#t-card .btn.ok").click()            # 맞혔어요: 기록하고 다음 카드
    assert saved(page) == 1 and page.locator("#pct").inner_text() == "20%"
    assert count(page) == "2 / 5" and card.locator(".q").inner_text() != first
    card.click()
    page.locator("#t-card .btn.no").click()            # 틀렸어요: 기록하지 않고 다음 카드
    assert saved(page) == 1 and count(page) == "3 / 5"
    chip(page, "card", "모르는 것만").click()           # 맞힌 한 장이 빠진다
    assert count(page) == "1 / 4"


def test_desktop_keyboard_moves_through_cards(desktop):
    page = desktop
    card = page.locator("#t-card .card")
    page.keyboard.press("Space")
    assert card.locator(".ans").count() == 1
    page.keyboard.press("ArrowRight")                  # 맞힘
    assert count(page) == "2 / 5" and saved(page) == 1
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowLeft")                   # 틀림
    assert count(page) == "3 / 5" and saved(page) == 1
    page.locator("#t-card .seg button", has_text="4지선다").click()
    page.keyboard.press("1")
    assert page.locator("#t-card .opt.right").count() == 1
    page.keyboard.press("Enter")
    assert page.locator("#t-card .opt.right").count() == 0 and count(page) == "2 / 5"


def test_desktop_search_filters_the_index(desktop):
    page = desktop
    page.locator("nav [data-t=term]").click()
    assert page.locator("#t-term .count").inner_text() == "5개"
    box = page.locator("#t-term input[type=search]")
    box.fill("round")
    assert page.locator("#t-term .count").inner_text() == "1개"
    assert page.locator("#t-term .ab h3").inner_text() == "RR"
    box.fill("없는말")
    assert page.locator("#t-term .count").inner_text() == "0개"
    box.fill("")
    assert page.locator("#t-term .count").inner_text() == "5개"


def test_desktop_progress_survives_reload(browser, example):
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = open_page(browser, example, ctx=ctx)
    for _ in range(2):
        page.locator("#t-card .card").click()
        page.locator("#t-card .btn.ok").click()
    assert page.locator("#pct").inner_text() == "40%"
    page.reload()
    assert page.locator("#pct").inner_text() == "40%" and saved(page) == 2
    again = ctx.new_page()                             # 같은 브라우저에서 파일을 다시 연 경우
    again.goto(example.as_uri())
    assert again.locator("#pct").inner_text() == "40%"
    again.locator("#t-card .chip", has_text="모르는 것만").click()
    assert again.locator("#t-card .card .cnt").inner_text() == "1 / 3"
    assert page.errors == []
    ctx.close()


# ---------- 휴대폰 (Playwright 기기 설정) ----------

def test_phone_tap_flip_answer_and_grade(phone):
    page = phone
    assert page.evaluate("window.innerWidth") <= 430 and page.evaluate("'ontouchstart' in window")
    card = page.locator("#t-card .card")
    card.tap()
    assert card.locator(".ans b").inner_text() != ""
    page.locator("#t-card .btn.ok").tap()
    assert count(page) == "2 / 5" and saved(page) == 1
    page.locator("#t-card .btn.pri").tap()             # 정답 보기 버튼으로도 열린다
    assert card.locator(".ans").count() == 1
    page.locator("#t-card .btn.no").tap()
    assert count(page) == "3 / 5" and saved(page) == 1


def test_phone_swipe_grades_after_the_answer_is_shown(phone):
    page = phone
    page.evaluate(SWIPE, 120)                          # 답을 보기 전에는 밀어도 넘어가지 않는다
    assert count(page) == "1 / 5" and saved(page) == 0
    page.locator("#t-card .btn.pri").tap()
    page.evaluate(SWIPE, 120)                          # 오른쪽: 맞힘
    assert count(page) == "2 / 5" and saved(page) == 1
    page.locator("#t-card .btn.pri").tap()
    page.evaluate(SWIPE, -120)                         # 왼쪽: 틀림
    assert count(page) == "3 / 5" and saved(page) == 1


def test_phone_unit_filter_and_toggles(phone):
    page = phone
    chip(page, "card", "6장").tap()
    assert count(page) == "1 / 2"
    assert page.locator("#t-card .card .bd").inner_text() == "6장"
    chip(page, "card", "강조만").tap()
    assert count(page) == "1 / 1"
    chip(page, "card", "강조만").tap()
    chip(page, "card", "전체").tap()
    chip(page, "card", "순서대로").tap()
    assert count(page) == "1 / 5"
    assert page.locator("#t-card .card .q").inner_text().startswith("준비 큐에 먼저 도착한")


def test_phone_multiple_choice(phone):
    page = phone
    page.locator("#t-card .seg button", has_text="4지선다").tap()
    opts = page.locator("#t-card .opt")
    assert opts.count() == 4
    labels = [x.inner_text() for x in page.locator("#t-card .opt span").all()]
    assert len(set(labels)) == 4
    question = page.locator("#t-card .card .q").inner_text().strip()
    answer = next(x["term"] for x in tab(EXAMPLE, "term")["items"] if x["desc"] == question)
    wrong = next(i for i, text in enumerate(labels) if text != answer)
    opts.nth(wrong).tap()
    assert page.locator("#t-card .opt.wrong").count() == 1
    assert page.locator("#t-card .opt.right span").inner_text() == answer
    assert saved(page) == 0
    opts.nth(labels.index(answer)).tap()               # 한 번 고른 뒤에는 바뀌지 않는다
    assert page.locator("#t-card .opt.wrong").count() == 1 and saved(page) == 0
    page.locator("#t-card .btn.pri").tap()
    assert count(page) == "2 / 5" and page.locator("#t-card .opt.right").count() == 0


def test_phone_portrait_has_no_sideways_overflow(phone):
    page = phone
    assert page.evaluate("window.innerHeight > window.innerWidth")
    assert no_sideways_scroll(page)
    page.locator("#t-card .seg button", has_text="코드").tap()
    pre = page.locator("#t-card .card pre").first
    assert pre.evaluate("e => e.scrollWidth <= e.clientWidth + 1")       # 예시의 코드는 화면 안에 들어온다
    page.locator("#t-card .card").tap()
    assert page.locator("#t-card .card pre.out").count() == 1 and no_sideways_scroll(page)
    for tab_id in ("term", "table", "essay", "trap"):
        page.locator(f"nav [data-t={tab_id}]").tap()
        assert no_sideways_scroll(page), tab_id
    page.locator("nav [data-t=table]").tap()
    for box in page.locator("#t-table .tw").all():
        assert box.evaluate("e => e.scrollWidth <= e.clientWidth + 1")   # 표가 틀 밖으로 밀리지 않는다
    masked = page.locator("#t-table .mask").count()
    page.locator("#t-table td").first.tap()
    assert page.locator("#t-table .mask").count() == masked - 1


def test_phone_wide_table_and_long_code_scroll_inside_their_box(tmp_path, browser):
    deck = copy.deepcopy(EXAMPLE)
    tab(deck, "card")["items"][5]["code"] = "int very_long_variable_name = another_long_function_name(first_argument, second_argument);"
    tab(deck, "table")["items"][0].update(head=["구분", "하나", "둘", "셋", "넷", "다섯"],
                                          rows=[["기준", "값이 꽤 긴 칸", "값이 꽤 긴 칸", "값이 꽤 긴 칸", "값이 꽤 긴 칸", "값이 꽤 긴 칸"]])
    page = open_page(browser, build(tmp_path, deck), **DEVICES[PHONE])
    page.locator("#t-card .seg button", has_text="코드").tap()
    page.locator("#t-card .chip", has_text="순서대로").tap()
    assert scrolls_inside(page.locator("#t-card .card pre").first)   # 넘치는 코드는 블록 안에서만 밀린다
    assert no_sideways_scroll(page)
    page.locator("nav [data-t=table]").tap()
    assert scrolls_inside(page.locator("#t-table .tw").first)        # 넓은 표도 틀 안에서만 밀린다
    assert no_sideways_scroll(page)
    assert page.errors == []
