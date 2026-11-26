#!/usr/bin/env python3
"""Mermaid 그림을 미리 그려 문서에 넣고 Mermaid를 뺀다. build.py가 부른다.
따로 쓸 때: python3 scripts/bake.py 문서.html  (브라우저 없이 빌드한 문서를 나중에 바꿀 때)
Playwright와 브라우저가 필요하다. 없으면 Unavailable을 던지고, build.py는 Mermaid를 내장한 채로 둔다.
종료 코드: 0 넣었다(넣을 그림이 없어도 0), 1 그리지 못했다, 3 Playwright나 브라우저가 없다.
"""
import os
import pathlib
import re
import sys
import tempfile

# 넓은 판은 데스크톱 본문 폭에서, 좁은 판은 휴대폰 폭에서 그린다. 템플릿이 640px에서 둘을 바꿔 보인다
WIDE = dict(viewport={"width": 1280, "height": 900})
NARROW = dict(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True)
PRE = re.compile(r'<pre class="mermaid">.*?</pre>', re.S)
LIBRARY = re.compile(r'<script data-mermaid="[^"]*">.*?</script>', re.S)
# 그릴 때만 글자 사이를 이만큼 벌려 상자에 여유를 두고, 넣은 뒤에는 지운다. 템플릿은 이 값을 받아 쓴다
SLACK = "0.1207em"
SLACK_RULE = re.compile(r"letter-spacing:\s*%s;?" % re.escape(SLACK))


NUMBER = re.compile(r"-?\d+\.\d{3,}")


def short(match):
    return ("%.2f" % float(match.group(0))).rstrip("0").rstrip(".")


class Unavailable(Exception):
    """Playwright나 브라우저가 없다."""


class Failed(Exception):
    """그림을 그리지 못했다."""


def launch(pw):
    for options in ({}, {"channel": "chrome"}):
        try:
            return pw.chromium.launch(**options)
        except Exception:
            continue
    raise Unavailable("브라우저(Chromium 또는 Chrome)를 찾지 못했다")


def draw(browser, uri, options):
    context = browser.new_context(**options)
    try:
        page = context.new_page()
        page.add_init_script("window.__reportBake = '%s'" % SLACK)
        page.goto(uri)
        page.evaluate("() => window.reportReady")
        svgs = page.evaluate("[...document.querySelectorAll('pre.mermaid')].map(e => e.querySelector('svg') ? e.innerHTML : '')")
    finally:
        context.close()
    if not all(svgs):
        raise Failed("그려지지 않은 그림이 %d개 있다" % svgs.count(""))
    return svgs


def tidy(svg, new_id):
    """id를 문서 안에서 겹치지 않게 바꾸고 스타일을 떼어 낸다. (그림, 스타일)을 돌려준다."""
    old_id = re.search(r'<svg[^>]*\sid="([^"]+)"', svg).group(1)
    svg = svg.replace(old_id, new_id)
    # Mermaid가 접두어를 붙이지 않는 id(시퀀스의 actor0 등)도 그림마다 다르게 한다
    for loose in sorted({i for i in re.findall(r'\sid="([^"]+)"', svg) if not i.startswith(new_id)}, key=len, reverse=True):
        renamed = "%s-%s" % (new_id, loose)
        svg = re.sub(r'(\s(?:id|aria-labelledby|aria-describedby)="|url\(#|href="#)%s(?=[)"])' % re.escape(loose),
                     lambda m: m.group(1) + renamed, svg)
    # 좌표의 긴 소수와 다시 그릴 때만 쓰는 값이 그림 크기의 대부분이라 줄인다
    svg = re.sub(r'\sdata-points="[^"]*"', "", svg)
    svg = re.sub(r'(\s(?:d|points|transform)=")([^"]*)"', lambda m: m.group(1) + NUMBER.sub(short, m.group(2)) + '"', svg)
    found = re.search(r"<style>(.*?)</style>", svg, re.S)
    style = found.group(1) if found else ""
    svg = svg.replace(found.group(0), "", 1) if found else svg
    style = SLACK_RULE.sub("", style.replace("#" + new_id, ".MMK"))
    style = re.sub(r"[^{}]+\{\s*\}", "", style)
    return svg, style


def with_class(svg, name):
    head = re.match(r"<svg[^>]*>", svg).group(0)
    if re.search(r'\sclass="', head):
        return svg.replace(head, re.sub(r'(\sclass=")', r"\g<1>%s " % name, head, count=1), 1)
    return svg.replace(head, head[:4] + ' class="%s"' % name + head[4:], 1)


def bake(html):
    """(바꾼 문서, 넣은 그림 수)를 돌려준다. 그림이 없으면 문서를 그대로 돌려준다."""
    count = len(PRE.findall(html))
    if not count:
        return html, 0
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise Unavailable("playwright가 설치되어 있지 않다")

    folder = tempfile.mkdtemp(prefix="report-bake-")
    source = os.path.join(folder, "source.html")
    try:
        with open(source, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
        uri = pathlib.Path(source).as_uri()
        with sync_playwright() as pw:
            browser = launch(pw)
            try:
                wide, narrow = draw(browser, uri, WIDE), draw(browser, uri, NARROW)
            finally:
                browser.close()
    finally:
        if os.path.exists(source):
            os.remove(source)
        os.rmdir(folder)

    styles, blocks = [], []
    for number, pair in enumerate(zip(wide, narrow), 1):
        parts = []
        for kind, svg in zip(("wide", "narrow"), pair):
            svg, style = tidy(svg, "mm%s%d" % (kind[0], number))
            if style not in styles:
                styles.append(style)
            # 같은 스타일을 쓰는 그림끼리 클래스 하나를 나눠 쓴다
            svg = with_class(svg, "mm-k%d" % (styles.index(style) + 1))
            parts.append('<div class="mm-%s">%s</div>' % (kind, svg))
        blocks.append("".join(parts))

    order = iter(blocks)
    html = PRE.sub(lambda m: next(order), html)
    html = LIBRARY.sub("", html, count=1)
    html = re.sub(r'<noscript><ol class="mm-text">.*?</ol></noscript>', "", html, flags=re.S)
    sheet = "".join(s.replace(".MMK", ".mm-k%d" % n) for n, s in enumerate(styles, 1))
    html = html.replace("</head>", '<style data-mermaid-baked="%d">%s</style>\n</head>' % (count, sheet), 1)
    return html, count


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    path = sys.argv[1]
    with open(path, encoding="utf-8") as f:
        html = f.read()
    try:
        html, count = bake(html)
    except Unavailable as e:
        print("그림을 미리 그리지 못했다: %s" % e)
        sys.exit(3)
    except Exception as e:
        print("그림을 미리 그리지 못했다: %s" % (str(e).splitlines() or [type(e).__name__])[0])
        sys.exit(1)
    if count:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
    print("그림 %d개를 미리 그려 넣었다 (%s bytes)" % (count, format(os.path.getsize(path), ",")))


if __name__ == "__main__":
    main()
