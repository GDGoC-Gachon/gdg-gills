#!/usr/bin/env python3
"""화면 QA. 사용: python3 scripts/qa.py [문서.html ...]
문서를 주면 챕터별 화면을 문서 옆 "<이름>.화면" 폴더에 남긴다 (데스크톱과 휴대폰). 남긴 화면은 직접 열어 본다.
문서를 주지 않으면 assets/qa/의 점검용 문서와 예시를 빌드해 본다. QA_SHOTS=폴더를 주면 모든 화면 크기의 화면을 그 폴더에 남긴다.
종료 코드: 0 통과, 1 문제 있음, 3 playwright나 브라우저가 없어 건너뜀.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright 없음: 건너뜀")
    sys.exit(3)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIXTURES = ["assets/qa/research.json", "assets/qa/study.json", "assets/example-report.json"]
MOBILE = dict(device_scale_factor=2, is_mobile=True, has_touch=True)
DEVICES = {
    "Small 320x568": dict(viewport={"width": 320, "height": 568}, **MOBILE),
    "Galaxy S20 360x800": dict(viewport={"width": 360, "height": 800}, **MOBILE),
    "iPhone SE 375x667": dict(viewport={"width": 375, "height": 667}, **MOBILE),
    "iPhone 14 Pro 393x852": dict(viewport={"width": 393, "height": 852}, **MOBILE),
    "iPad 768x1024": dict(viewport={"width": 768, "height": 1024}, **MOBILE),
    "Landscape 844x390": dict(viewport={"width": 844, "height": 390}, **MOBILE),
    "Desktop 1280x800": dict(viewport={"width": 1280, "height": 800}),
}
# 문서 옆에 남겨 직접 볼 화면
KEEP = {"Desktop 1280x800": "데스크톱", "iPhone 14 Pro 393x852": "휴대폰"}
assert set(KEEP) <= set(DEVICES)

# 지금 보이는 챕터 하나를 검사한다. 옆으로 미는 영역(.scroll, pre) 안은 화면 밖으로 나가도 된다.
CHECK = r"""(opts) => {
  const out = [];
  const de = document.documentElement, vw = de.clientWidth;
  const name = el => el.tagName.toLowerCase() + (el.classList[0] ? '.' + el.classList[0] : '');
  const scrolls = el => el.closest('.scroll, pre');
  const shown = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const hit = (a, b, gap) => a.left < b.right - gap && a.right > b.left + gap && a.top < b.bottom - gap && a.bottom > b.top + gap;
  if (de.scrollWidth > vw + 1) out.push('가로 스크롤 ' + (de.scrollWidth - vw) + 'px');
  const scope = document.querySelector('.chapter.active');
  const all = [...scope.querySelectorAll('*'), ...document.querySelectorAll('.pager *, .menu, .menu *, .present-bar *')];
  for (const el of all) {
    if (!shown(el) || scrolls(el) || el.classList.contains('sr')) continue;
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1 || r.left < -1) out.push('화면 밖 ' + name(el) + ' ' + Math.round(Math.max(r.right - vw, -r.left)) + 'px');
    const cs = getComputedStyle(el);
    if (el.children.length === 0 && el.scrollWidth > el.clientWidth + 2 && cs.overflowX === 'hidden' && cs.textOverflow !== 'ellipsis')
      out.push('잘린 글자 ' + name(el) + ' "' + el.textContent.trim().slice(0, 16) + '"');
  }
  // 글자 크기: SVG는 그려진 배율까지 곱한다
  for (const el of all) {
    if (!shown(el) || !el.textContent.trim() || [...el.childNodes].every(n => n.nodeType !== 3 || !n.textContent.trim())) continue;
    let size = parseFloat(getComputedStyle(el).fontSize);
    const svg = el.closest('svg');
    if (svg && svg.viewBox.baseVal.width) size *= svg.getBoundingClientRect().width / svg.viewBox.baseVal.width;
    if (size < opts.minFont - 0.05) out.push('작은 글자 ' + size.toFixed(1) + 'px ' + name(el) + ' "' + el.textContent.trim().slice(0, 12) + '"');
  }
  // 겹침: 차트 글자끼리, 순서도 노드끼리, 순서도 화살표 이름과 노드, 이전과 다음
  const boxes = sel => [...scope.querySelectorAll(sel)].filter(shown).map(el => [el, el.getBoundingClientRect()]);
  const pairs = (list, label, gap) => { for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++)
    if (hit(list[i][1], list[j][1], gap)) out.push(label + ' 겹침 "' + list[i][0].textContent.trim().slice(0, 10) + '" / "' + list[j][0].textContent.trim().slice(0, 10) + '"'); };
  for (const svg of scope.querySelectorAll('.plot svg')) {
    const texts = [...svg.querySelectorAll('text')].map(el => [el, el.getBoundingClientRect()]);
    pairs(texts, '차트 글자', 0.5);
    const box = svg.getBoundingClientRect();
    for (const [el, r] of texts) if (r.left < box.left - 1 || r.right > box.right + 1) out.push('차트 밖 글자 "' + el.textContent + '"');
  }
  // Mermaid 그림: 그려졌는지, 노드끼리 겹치는지, 글자가 노드 밖으로 나가는지, 이름표가 노드를 가리는지
  if (document.documentElement.classList.contains('mm-failed')) out.push('Mermaid 그림을 그리지 못했다');
  for (const pre of scope.querySelectorAll('pre.mermaid')) if (!pre.querySelector('svg')) out.push('그려지지 않은 Mermaid 그림');
  for (const svg of scope.querySelectorAll('.mm svg')) {
    const box = svg.getBoundingClientRect();
    const nodes = [...svg.querySelectorAll('g.node')].map(el => [el, el.getBoundingClientRect()]);
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++)
      if (hit(nodes[i][1], nodes[j][1], 1)) out.push('다이어그램 노드 겹침 "' + nodes[i][0].textContent.trim().slice(0, 10) + '" / "' + nodes[j][0].textContent.trim().slice(0, 10) + '"');
    for (const [el, n] of nodes) {
      const label = el.querySelector('.nodeLabel');
      if (!label) continue;
      const r = label.getBoundingClientRect();
      if (r.width > n.width + 1 || r.height > n.height + 1) out.push('다이어그램 노드 밖 글자 "' + label.textContent.trim().slice(0, 12) + '"');
    }
    const names = [...svg.querySelectorAll('.edgeLabel p, text.messageText, text.noteText')].filter(el => el.textContent.trim()).map(el => [el, el.getBoundingClientRect()]);
    pairs(names, '다이어그램 글자', 1);
    for (const [el, r] of names) for (const [, n] of nodes) if (el.tagName.toLowerCase() === 'p' && hit(r, n, 2)) out.push('화살표 이름이 노드와 겹침 "' + el.textContent.trim() + '"');
    for (const el of svg.querySelectorAll('g.node, g.cluster, text, .edgeLabel p')) {
      const r = el.getBoundingClientRect();
      if (r.width && (r.left < box.left - 2 || r.right > box.right + 2 || r.top < box.top - 2 || r.bottom > box.bottom + 2)) { out.push('다이어그램 밖으로 나간 요소'); break; }
    }
  }
  for (const row of scope.querySelectorAll('.bar')) {
    const bar = row.querySelector('i').getBoundingClientRect(), value = row.querySelector('b').getBoundingClientRect();
    if (value.left < bar.right - 1) out.push('막대와 값 겹침 "' + row.title + '"');
  }
  const pager = [...document.querySelectorAll('.pager button')].filter(shown).map(el => [el, el.getBoundingClientRect()]);
  pairs(pager, '이전과 다음', 0);
  if (opts.touch) for (const el of document.querySelectorAll('.menu, .pager button, .present-bar button, .check summary, .data summary')) {
    if (!shown(el) || el.disabled) continue;
    const r = el.getBoundingClientRect();
    if (r.height < 40) out.push('누르기 작은 버튼 ' + Math.round(r.height) + 'px ' + name(el) + ' "' + el.textContent.trim().slice(0, 8) + '"');
  }
  return out;
}"""


def build_fixtures(folder):
    pages = []
    for rel in FIXTURES:
        out = os.path.join(folder, os.path.basename(rel).replace(".json", ".html"))
        r = subprocess.run([sys.executable, os.path.join(HERE, "build.py"), os.path.join(ROOT, rel), out],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            sys.exit("점검용 문서를 빌드하지 못했다: %s\n%s" % (rel, r.stdout + r.stderr))
        pages.append(out)
    return pages


def open_doc(page, url):
    page.goto(url)
    page.evaluate("() => window.reportReady")


class Run:
    def __init__(self):
        self.fails = []
        self.checks = 0
        self.shots = None
        self.all_shots = os.environ.get("QA_SHOTS")
        self.doc = self.name = ""
        self.saved = []

    def fail(self, where, issues):
        self.checks += 1
        for issue in sorted(set(issues)):
            self.fails.append("[%s] %s" % (where, issue))

    def expect(self, where, ok, message):
        self.fail(where, [] if ok else [message])

    def shot(self, page, number, title):
        safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in title).strip()[:30]
        targets = []
        if self.all_shots:
            targets.append(os.path.join(self.all_shots, "%s-%s-%02d-%s.png" % (os.path.splitext(self.doc)[0], self.name.replace(" ", "_"), number, safe)))
        if self.shots and self.name in KEEP:
            targets.append(os.path.join(self.shots, "%s-%02d-%s.png" % (KEEP[self.name], number, safe)))
        for path in targets:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            page.screenshot(path=path, full_page=True)
        if len(targets) and targets[-1].startswith(self.shots or "\0"):
            self.saved.append(targets[-1])

    def chapters(self, page, where, touch, mode):
        total = page.locator(".chapter").count()
        for i in range(total):
            page.evaluate("i => { history.pushState(null, '', '#ch-' + (i + 1)); window.dispatchEvent(new PopStateEvent('popstate')); }", i)
            self.expect("%s %s ch-%d" % (where, mode, i + 1), page.locator(".chapter.active").count() == 1, "챕터가 하나만 보여야 한다")
            self.fail("%s %s ch-%d" % (where, mode, i + 1), page.evaluate(CHECK, {"minFont": 11, "touch": touch}))
            if page.evaluate("() => [...document.querySelectorAll('.chapter.active details')].map(d => d.open = true).length"):
                self.fail("%s %s ch-%d 펼침" % (where, mode, i + 1), page.evaluate(CHECK, {"minFont": 11, "touch": touch}))
                page.evaluate("() => document.querySelectorAll('.chapter.active details').forEach(d => d.open = false)")
            if mode == "기본":
                self.shot(page, i + 1, page.locator(".chapter.active").get_attribute("data-title") or "")

    def device(self, browser, name, options, url, doc):
        where = "%s / %s" % (doc, name)
        self.doc, self.name = doc, name
        context = browser.new_context(**options)
        try:
            self.walk(context.new_page(), where, name, options, url)
        except Exception as e:  # 한 화면에서 멈춰도 나머지 결과를 잃지 않는다
            self.fail(where, ["확인하다 멈춤: %s" % str(e).splitlines()[0]])
        finally:
            context.close()

    def walk(self, page, where, name, options, url):
        touch = bool(options.get("is_mobile"))
        narrow = options["viewport"]["width"] <= 900
        errors = []
        page.on("pageerror", lambda e: errors.append("스크립트 오류: %s" % e))
        open_doc(page, url)
        self.chapters(page, where, touch, "기본")

        # 챕터 이동: 메뉴, 소제목, 출처, 이전과 다음
        open_doc(page, url)
        if narrow:
            self.expect(where, page.locator("#side").evaluate("el => getComputedStyle(el).visibility") == "hidden", "닫힌 메뉴가 숨겨져 있어야 한다")
            page.locator("#btn-menu").click()
            try:  # 열리는 움직임이 끝날 때까지 기다린다. 정해진 시간만 기다리면 느린 기기에서 가끔 틀린다
                page.wait_for_function("() => document.querySelector('#side').getBoundingClientRect().x >= 0", timeout=3000)
            except Exception:
                pass
            box = page.locator("#side").bounding_box()
            self.expect(where, box and box["x"] >= 0 and box["x"] + box["width"] <= options["viewport"]["width"], "메뉴가 화면 안에 열려야 한다")
            self.fail(where + " 메뉴", page.evaluate("""() => [...document.querySelectorAll('.toc > li > a, .side-foot button')]
                .filter(el => el.getBoundingClientRect().height < 40).map(el => '누르기 작은 메뉴 항목 "' + el.textContent.trim().slice(0, 8) + '"')"""))
        page.locator(".toc > li:nth-child(2) > a").click()
        page.wait_for_timeout(300)
        self.expect(where, page.locator(".chapter.active").get_attribute("id") == "ch-2", "메뉴에서 챕터를 고르면 그 챕터로 가야 한다")
        if narrow:
            self.expect(where, "menu-open" not in (page.locator("body").get_attribute("class") or ""), "챕터를 고르면 메뉴가 닫혀야 한다")
        for kind, link in (("소제목", ".toc > li.active .sub a"), ("출처", ".chapter.active sup.cite a")):
            if page.locator(link).count() == 0:
                continue
            if narrow and kind == "소제목":
                page.locator("#btn-menu").click()
                page.wait_for_timeout(300)
            target = page.locator(link).first.get_attribute("href")
            page.locator(link).first.click()
            page.wait_for_timeout(300)
            top = page.evaluate("id => document.getElementById(id).getBoundingClientRect().top", target[1:])
            bar = page.evaluate("() => { const m = document.querySelector('.menu'); const r = m.getBoundingClientRect(); return r.height ? r.bottom : 0; }")
            self.expect(where, bar - 1 <= top <= options["viewport"]["height"], "%s로 이동하면 대상이 보여야 한다 (위치 %d, 상단 바 %d)" % (kind, top, bar))
            page.go_back()
            page.wait_for_timeout(200)
        open_doc(page, url)
        page.locator("#btn-next").click()
        self.expect(where, page.locator(".chapter.active").get_attribute("id") == "ch-2", "다음을 누르면 다음 챕터로 가야 한다")

        # 다크 테마
        open_doc(page, url)
        page.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
        dark = page.evaluate("""() => { const lum = c => { const [r, g, b] = c.match(/\\d+/g).map(Number); return (r * 299 + g * 587 + b * 114) / 1000; };
            const cs = getComputedStyle(document.body); const svg = [...document.querySelectorAll('svg text:not(.sequenceNumber)')].map(t => lum(getComputedStyle(t).fill));
            return {bg: lum(cs.backgroundColor), ink: lum(cs.color), svgMin: svg.length ? Math.min(...svg) : 255}; }""")
        self.expect(where + " 다크", dark["bg"] < 60 and dark["ink"] > 180 and dark["svgMin"] > 110, "다크 테마에서 배경은 어둡고 글자는 밝아야 한다 %s" % dark)
        if name.startswith(("Small", "Desktop")):
            self.chapters(page, where, touch, "다크")
        page.evaluate("document.documentElement.removeAttribute('data-theme')")

        # 발표 모드
        open_doc(page, url)
        page.keyboard.press("p")
        self.expect(where + " 발표", page.locator("#present-bar").is_visible() and not page.locator("#side").is_visible(), "발표 모드에서 사이드바가 사라지고 아래 바가 보여야 한다")
        self.chapters(page, where, touch, "발표")
        covered = page.evaluate("""() => { window.scrollTo(0, document.documentElement.scrollHeight);
            const last = [...document.querySelectorAll('.chapter.active > *')].pop().getBoundingClientRect();
            return last.bottom - document.getElementById('present-bar').getBoundingClientRect().top; }""")
        self.expect(where + " 발표", covered <= 0, "끝까지 내렸을 때 아래 바가 내용을 가리면 안 된다 (%dpx)" % covered)
        page.keyboard.press("Escape")
        self.expect(where + " 발표", not page.locator("#present-bar").is_visible(), "Esc로 발표 모드가 끝나야 한다")

        # 인쇄 레이아웃: A4 세로 폭에서 본다
        page.set_viewport_size({"width": 794, "height": 1123})
        page.emulate_media(media="print")
        printed = page.evaluate("""() => ({
            hidden: [...document.querySelectorAll('.chapter')].filter(c => getComputedStyle(c).display === 'none').length,
            chrome: [...document.querySelectorAll('.side, .menu, .pager, .present-bar')].filter(e => getComputedStyle(e).display !== 'none').length,
            clipped: [...document.querySelectorAll('.scroll')].filter(e => getComputedStyle(e).overflowX !== 'visible').length,
            wide: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
        self.expect(where + " 인쇄", printed["hidden"] == 0, "인쇄에서는 모든 챕터가 보여야 한다")
        self.expect(where + " 인쇄", printed["chrome"] == 0, "인쇄에서는 사이드바와 버튼이 없어야 한다")
        self.expect(where + " 인쇄", printed["clipped"] == 0, "인쇄에서는 옆으로 미는 영역이 펼쳐져야 한다")
        self.expect(where + " 인쇄", printed["wide"] <= 1, "인쇄 폭을 넘는 내용이 있다 (%dpx)" % printed["wide"])
        self.fail(where, errors)


def launch(pw):
    """내려받은 Chromium이 없으면 설치된 Chrome으로 연다."""
    try:
        return pw.chromium.launch()
    except Exception:
        try:
            return pw.chromium.launch(channel="chrome")
        except Exception:
            print("브라우저 없음: `playwright install chromium`을 실행하거나 Chrome을 설치한다. 건너뜀")
            sys.exit(3)


def main():
    pages = [os.path.abspath(p) for p in sys.argv[1:]]
    given = bool(pages)
    with tempfile.TemporaryDirectory() as folder:
        if not pages:
            pages = build_fixtures(folder)
        run = Run()
        with sync_playwright() as pw:
            browser = launch(pw)
            for path in pages:
                run.shots = os.path.splitext(path)[0] + ".화면" if given else None
                if run.shots and os.path.isdir(run.shots):  # 지난 빌드의 화면이 섞이지 않게 한다
                    for old in os.listdir(run.shots):
                        if old.endswith(".png") and old.split("-")[0] in KEEP.values():
                            os.remove(os.path.join(run.shots, old))
                for name, options in DEVICES.items():
                    run.device(browser, name, options, pathlib.Path(path).as_uri(), os.path.basename(path))
            browser.close()
    print("문서 %d개 x 화면 %d개, 확인 %d건" % (len(pages), len(DEVICES), run.checks))
    if run.saved:
        print("화면 %d장을 남겼다. 하나씩 열어 글자가 깨지거나 겹친 곳이 없는지 직접 본다:" % len(run.saved))
        for folder in sorted({os.path.dirname(p) for p in run.saved}):
            print(" - " + folder)
    if run.fails:
        print("FAIL %d건:" % len(run.fails))
        for line in run.fails:
            print(" - " + line)
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
