#!/usr/bin/env python3
"""report.json + assets/template.html -> 단일 오프라인 HTML.

사용:  python3 scripts/build.py report.json 출력파일.html [--no-bake]
형식은 references/report-schema.md. 내용에 문제가 있으면 전부 모아 알리고 1로 끝난다.
순서도, 컴포넌트, 시퀀스는 Playwright와 브라우저가 있으면 미리 그려 넣는다(bake.py). 없거나 --no-bake면 Mermaid를 내장한다.
"""
import base64
import html
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(os.path.dirname(HERE), "assets", "template.html")

# 종류별 챕터 구성: (role, 표시 이름, 필수, 여러 개 허용). 이 순서대로만 쓸 수 있다.
KINDS = {
    "research": ("조사 보고", [
        ("background", "조사 배경과 질문", True, False),
        ("findings", "조사 내용", True, True),
        ("analysis", "비교와 해석", False, False),
        ("conclusion", "결론", True, False),
    ]),
    "team": ("팀 프로젝트", [
        ("goal", "목표와 범위", True, False),
        ("progress", "진행 내용", True, True),
        ("roles", "역할과 일정", True, False),
        ("issues", "문제와 결정할 것", False, False),
        ("next", "다음 할 일", True, False),
    ]),
    "study": ("공부 정리", [
        ("scope", "범위와 목표", True, False),
        ("concepts", "핵심 개념", True, True),
        ("examples", "예제와 풀이", False, True),
        ("pitfalls", "헷갈리는 점", False, False),
        ("check", "스스로 점검", True, False),
    ]),
}
SOURCES_REQUIRED = {"research", "study"}
CALLOUT = {"key": "핵심", "warn": "주의", "note": "참고"}
STATUS = {"done": "완료", "doing": "진행 중", "todo": "예정"}
# 차트 계열 색은 템플릿의 --c1..--c4뿐이다 (references/design-tokens.md)
SERIES_MAX = 4
DIAGRAMS = ("flow", "flowchart", "component", "sequence", "tree", "timeline")
MERMAID = os.path.join(os.path.dirname(HERE), "assets", "vendor", "mermaid.tiny.js")
MERMAID_VERSION = "12.3.0"
# 모양별 Mermaid 표기. 뒤의 :::이름은 템플릿의 CSS가 색을 입히는 갈고리다
MM_SHAPES = {"start": '(["%s"]):::term', "end": '(["%s"]):::done', "step": '["%s"]', "decision": '{{"%s"}}:::ask',
             "box": '["%s"]', "db": '[("%s")]:::store', "actor": '(["%s"]):::term', "external": '["%s"]:::ext'}
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
               ".webp": "image/webp", ".svg": "image/svg+xml"}
IMAGE_LIMIT = 5 * 1024 * 1024
SOURCE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
# 굵게는 영문, 숫자에 붙은 **를 제외한다: 2**10 같은 연산자를 지우지 않기 위해서다
INLINE = re.compile(r"(`[^`\n]+`|(?<![A-Za-z0-9])\*\*[^*\n]+\*\*(?![A-Za-z0-9])|\[\^[^\]\s]+\])")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fmt(value):
    """1,284 또는 12.5처럼 쓴다. 소수는 여섯째 자리까지 (number()가 그보다 작은 값을 막는다)."""
    if float(value).is_integer():
        return format(int(value), ",")
    return format(float(value), ",.6f").rstrip("0").rstrip(".")


def nice_ticks(low, high, target=4):
    """축 눈금을 1, 2, 2.5, 5의 배수로 잡는다. 값이 0에 가까우면 0에서 시작한다."""
    if low >= 0 and low <= high * 0.6:
        low = 0
    if low == high:  # 값이 모두 같으면 0을 한쪽 끝으로 잡는다
        low, high = (0, high) if high > 0 else ((low, 0) if low < 0 else (0, 1))
    raw = (high - low) / target
    mag = 10 ** math.floor(math.log10(raw))
    # fmt가 여섯째 자리까지만 쓰므로 그 자리에서는 2.5 간격을 쓰지 않는다
    step = max(next(m * mag for m in ((1, 2, 5, 10) if mag < 1e-5 else (1, 2, 2.5, 5, 10)) if raw <= m * mag), 1e-6)
    start = math.floor(low / step)
    end = math.ceil(high / step)
    return [round(i * step, 10) for i in range(start, end + 1)]


def text_width(text, size):
    """글꼴을 잴 수 없어 어림한다: 한글과 한자는 글자 크기만큼, 나머지는 그 절반 남짓."""
    return sum(size if ord(c) > 0x2E7F else size * 0.56 for c in text)


MM_CODES = str.maketrans({"#": "#35;", '"': "#quot;", "<": "#lt;", ">": "#gt;", ";": "#59;", ":": "#58;", "|": "#124;", "`": "#96;",
                          "%": "#37;", "&": "#38;"})


def mm_text(text):
    """Mermaid 문법을 깨는 글자를 Mermaid의 글자 코드로 바꾼다."""
    return " ".join(text.split()).translate(MM_CODES)


class Report:
    def __init__(self, data, base_dir):
        self.data = data
        self.base_dir = base_dir
        self.errors = []
        self.source_no = {}
        self.cited = set()
        self.uses_mermaid = False

    def err(self, where, message):
        self.errors.append("%s: %s" % (where, message))

    def text(self, value, where, required=True):
        if isinstance(value, str) and value.strip():
            return value.strip()
        if required or value not in (None, ""):
            self.err(where, "비어 있지 않은 문자열이어야 한다")
        return ""

    @staticmethod
    def one_of(value, options):
        return isinstance(value, str) and value in options

    def inline(self, value, where):
        out = []
        for part in INLINE.split(value):
            if part.startswith("`") and part.endswith("`") and len(part) > 2:
                out.append("<code>%s</code>" % html.escape(part[1:-1]))
            elif part.startswith("**") and part.endswith("**") and len(part) > 4:
                out.append("<strong>%s</strong>" % html.escape(part[2:-2]))
            elif part.startswith("[^") and part.endswith("]"):
                sid = part[2:-1]
                if sid not in self.source_no:
                    self.err(where, "출처 [^%s]가 sources에 없다" % sid)
                    continue
                self.cited.add(sid)
                out.append('<sup class="cite"><a href="#src-%s" aria-label="출처 %d">[%d]</a></sup>'
                           % (sid, self.source_no[sid], self.source_no[sid]))
            else:
                out.append(html.escape(part).replace("\n", "<br>"))
        return "".join(out)

    def paragraphs(self, value, where):
        return "".join("<p>%s</p>" % self.inline(p.strip(), where)
                       for p in re.split(r"\n\s*\n", value) if p.strip())

    def items(self, block, where, key="items"):
        value = block.get(key)
        if not isinstance(value, list) or not value:
            self.err(where, "%s는 비어 있지 않은 배열이어야 한다" % key)
            return []
        return value

    # ----- 블록 -----
    def block(self, block, where, anchors, chapter_id):
        if not isinstance(block, dict):
            self.err(where, "블록은 객체여야 한다")
            return ""
        kind = block.get("type")
        render = getattr(self, "block_" + str(kind), None)
        if kind == "heading":
            title = self.text(block.get("text"), where)
            anchor = "%s-h-%d" % (chapter_id, len(anchors) + 1)
            anchors.append((anchor, title))
            return '<h3 id="%s">%s</h3>' % (anchor, html.escape(title))
        if render is None:
            self.err(where, "알 수 없는 type %r" % (kind,))
            return ""
        return render(block, where)

    def block_text(self, block, where):
        return self.paragraphs(self.text(block.get("text"), where), where)

    def block_list(self, block, where):
        tag = "ol" if block.get("ordered") else "ul"
        rows = [self.inline(self.text(item, "%s.items[%d]" % (where, i)), where)
                for i, item in enumerate(self.items(block, where))]
        return "<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % r for r in rows), tag)

    def block_callout(self, block, where):
        tone = block.get("tone", "key")
        if not self.one_of(tone, CALLOUT):
            self.err(where, "tone은 key, warn, note 중 하나다")
            tone = "key"
        label = self.text(block.get("title"), where + ".title", required=False) or CALLOUT[tone]
        return '<div class="callout %s"><span class="label">%s</span>%s</div>' % (
            tone, html.escape(label), self.paragraphs(self.text(block.get("text"), where), where))

    def block_quote(self, block, where):
        body = self.paragraphs(self.text(block.get("text"), where), where)
        if block.get("source") is not None:
            body += "<p>%s</p>" % self.inline("[^%s]" % (block["source"],), where)
        return "<blockquote>%s</blockquote>" % body

    def block_code(self, block, where):
        code = block.get("text")
        if not isinstance(code, str) or not code.strip():
            self.err(where, "text는 비어 있지 않은 문자열이어야 한다")
            code = ""
        lang = self.text(block.get("lang"), where + ".lang", required=False)
        label = '<span class="lang">%s</span>' % html.escape(lang) if lang else ""
        return "<pre>%s<code>%s</code></pre>" % (label, html.escape(code.strip("\n")))

    def block_table(self, block, where):
        columns = self.items(block, where, "columns")
        rows = self.items(block, where, "rows")
        head = "".join('<th scope="col">%s</th>' % self.inline(self.text(c, where + ".columns"), where)
                       for c in columns)
        body = []
        for i, row in enumerate(rows):
            if not isinstance(row, list) or len(row) != len(columns):
                self.err("%s.rows[%d]" % (where, i), "칸 수가 columns(%d칸)와 같아야 한다" % len(columns))
                continue
            cells = []
            for cell in row:
                if isinstance(cell, bool) or not isinstance(cell, (str, int, float)):
                    self.err("%s.rows[%d]" % (where, i), "칸은 문자열이나 숫자여야 한다 (빈 칸은 \"\")")
                    cell = ""
                cells.append("<td>%s</td>" % self.inline(str(cell), where))
            body.append("<tr>%s</tr>" % "".join(cells))
        caption = self.text(block.get("caption"), where + ".caption", required=False)
        cap = "<caption>%s</caption>" % self.inline(caption, where) if caption else ""
        return ('<div class="table"><div class="scroll" tabindex="0"><table>%s<thead><tr>%s</tr></thead>'
                "<tbody>%s</tbody></table></div></div>") % (cap, head, "".join(body))

    def block_terms(self, block, where):
        rows = []
        for i, item in enumerate(self.items(block, where)):
            at = "%s.items[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "term과 desc를 가진 객체여야 한다")
                continue
            rows.append("<div><dt>%s</dt><dd>%s</dd></div>" % (
                html.escape(self.text(item.get("term"), at + ".term")),
                self.inline(self.text(item.get("desc"), at + ".desc"), at)))
        return '<dl class="terms">%s</dl>' % "".join(rows)

    def block_check(self, block, where):
        rows = []
        for i, item in enumerate(self.items(block, where)):
            at = "%s.items[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "q와 a를 가진 객체여야 한다")
                continue
            rows.append('<details class="check"><summary>%s</summary><div class="answer">%s</div></details>' % (
                self.inline(self.text(item.get("q"), at + ".q"), at),
                self.paragraphs(self.text(item.get("a"), at + ".a"), at)))
        return '<div class="checks">%s</div>' % "".join(rows)

    def block_tasks(self, block, where):
        rows = []
        for i, item in enumerate(self.items(block, where)):
            at = "%s.items[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "task, owner, due, status를 가진 객체여야 한다")
                continue
            status = item.get("status", "todo")
            if not self.one_of(status, STATUS):
                self.err(at + ".status", "done, doing, todo 중 하나다")
                status = "todo"
            rows.append('<tr><td>%s</td><td>%s</td><td>%s</td><td><span class="status %s">%s</span></td></tr>' % (
                self.inline(self.text(item.get("task"), at + ".task"), at),
                html.escape(self.text(item.get("owner"), at + ".owner")),
                html.escape(self.text(item.get("due"), at + ".due", required=False) or "미정"),
                status, STATUS[status]))
        return ('<div class="table"><div class="scroll" tabindex="0"><table><thead><tr><th scope="col">할 일</th>'
                '<th scope="col">담당</th><th scope="col">기한</th><th scope="col">상태</th></tr></thead>'
                "<tbody>%s</tbody></table></div></div>") % "".join(rows)

    def block_image(self, block, where):
        src = self.text(block.get("src"), where + ".src")
        alt = self.text(block.get("alt"), where + ".alt")
        caption = self.text(block.get("caption"), where + ".caption", required=False)
        uri = ""
        mime = IMAGE_TYPES.get(os.path.splitext(src)[1].lower())
        path = os.path.join(self.base_dir, src)
        if src and mime is None:
            self.err(where, "이미지는 png, jpg, gif, webp, svg만 넣을 수 있다")
        elif src and not os.path.isfile(path):
            self.err(where, "이미지 파일이 없다: %s" % src)
        elif src and os.path.getsize(path) > IMAGE_LIMIT:
            self.err(where, "이미지가 5MB를 넘는다: %s" % src)
        elif src:
            with open(path, "rb") as f:
                uri = "data:%s;base64,%s" % (mime, base64.b64encode(f.read()).decode("ascii"))
        cap = "<figcaption>%s</figcaption>" % self.inline(caption, where) if caption else ""
        return '<figure><img src="%s" alt="%s">%s</figure>' % (uri, html.escape(alt, quote=True), cap)

    # ----- 차트와 다이어그램 -----
    def number(self, value, where):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            self.err(where, "숫자여야 한다")
            return 0
        if abs(value) > 1e15 or 0 < abs(value) < 1e-6:
            self.err(where, "0이거나, 크기가 0.000001 이상 1,000조 이하여야 한다")
            return 0
        if isinstance(value, float) and abs(round(value, 6) - value) > 1e-12 * max(1.0, abs(value)):
            self.err(where, "소수는 여섯째 자리까지 쓴다")
            return 0
        return value

    def chart_data(self, block, where):
        labels = [self.text(v, "%s.labels[%d]" % (where, i)) for i, v in enumerate(self.items(block, where, "labels"))]
        if len(set(labels)) != len(labels):
            self.err(where + ".labels", "항목 이름이 겹친다")
        series = []
        raw = self.items(block, where, "series")
        if len(raw) > SERIES_MAX:
            self.err(where + ".series", "계열은 %d개까지다" % SERIES_MAX)
            raw = raw[:SERIES_MAX]
        for i, item in enumerate(raw):
            at = "%s.series[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "name과 values를 가진 객체여야 한다")
                continue
            values = item.get("values")
            if not isinstance(values, list) or len(values) != len(labels):
                self.err(at + ".values", "labels(%d개)와 개수가 같은 배열이어야 한다" % len(labels))
                values = [0] * len(labels)
            values = [self.number(v, "%s.values[%d]" % (at, j)) for j, v in enumerate(values)]
            name = self.text(item.get("name"), at + ".name", required=len(raw) > 1)
            series.append((name, values))
        names = [name for name, _ in series if name]
        if len(set(names)) != len(names):
            self.err(where + ".series", "계열 이름이 겹친다")
        return labels, series

    def chart_frame(self, block, title, unit, labels, series, body):
        """제목, 범례, 그림, 값 표를 한 틀로 묶는다. 값은 표로 전부 남긴다."""
        head = "<figcaption>%s%s</figcaption>" % (
            html.escape(title), '<span class="unit">단위: %s</span>' % html.escape(unit) if unit else "")
        legend = ""
        if len(series) > 1:
            legend = '<ul class="legend for-%s">%s</ul>' % (block.get("kind"), "".join(
                '<li><i class="s%d"></i>%s</li>' % (k + 1, html.escape(name)) for k, (name, _) in enumerate(series)))
        names = [name or title for name, _ in series]
        rows = "".join("<tr><td>%s</td>%s</tr>" % (
            html.escape(label), "".join("<td>%s</td>" % fmt(values[i]) for _, values in series))
            for i, label in enumerate(labels))
        table = ('<details class="data"><summary>표로 보기</summary><div class="scroll" tabindex="0"><table><thead><tr>'
                 '<th scope="col">항목</th>%s</tr></thead><tbody>%s</tbody></table></div></details>') % (
            "".join('<th scope="col">%s</th>' % html.escape(n) for n in names), rows)
        return '<figure class="chart">%s%s%s%s</figure>' % (head, legend, body, table)

    def block_chart(self, block, where):
        kind = block.get("kind")
        if not self.one_of(kind, ("bar", "line")):
            self.err(where + ".kind", "bar, line 중 하나다")
            return ""
        labels, series = self.chart_data(block, where)
        if len(labels) < 2:
            self.err(where + ".labels", "항목이 2개 이상이어야 한다 (하나면 글로 쓴다)")
        if not labels or not series:
            return ""
        title = self.text(block.get("title"), where + ".title")
        unit = self.text(block.get("unit"), where + ".unit", required=False)
        draw = self.chart_bar if kind == "bar" else self.chart_line
        return self.chart_frame(block, title, unit, labels, series, draw(block, where, title, unit, labels, series))

    def chart_bar(self, block, where, title, unit, labels, series):
        if len(labels) > 20:
            self.err(where + ".labels", "막대 차트의 항목은 20개까지다")
        values = [v for _, vs in series for v in vs]
        if min(values) < 0:
            self.err(where, "막대 차트의 값은 0 이상이어야 한다")
        top = max(values) or 1
        highlight = block.get("highlight")
        if isinstance(highlight, str):
            highlight = highlight.strip()
        if highlight is not None and (len(series) > 1 or highlight not in labels):
            self.err(where + ".highlight", "계열이 하나일 때 labels에 있는 항목 하나만 쓸 수 있다")
            highlight = None
        rows = []
        for i, label in enumerate(labels):
            bars = []
            for k, (name, vs) in enumerate(series):
                tone = "mute" if highlight is not None and label != highlight else "s%d" % (k + 1)
                tip = "%s%s: %s%s" % (label, ", " + name if len(series) > 1 else "", fmt(vs[i]), unit)
                bars.append('<span class="bar" title="%s"><i class="%s" style="--f:%.4f"></i><b>%s</b></span>' % (
                    html.escape(tip, quote=True), tone, max(vs[i], 0) / top, fmt(vs[i])))
            rows.append('<div class="bar-row"><span class="bar-label">%s</span><span class="bar-group">%s</span></div>' % (
                html.escape(label), "".join(bars)))
        # 값 라벨이 들어갈 폭을 가장 긴 값에 맞춰 비워 둔다
        pad = 1.2 + 0.62 * max(len(fmt(v)) for v in values)
        return '<div class="bars" style="--pad:%.1fem">%s</div>' % (pad, "".join(rows))

    def chart_line(self, block, where, title, unit, labels, series):
        if len(labels) > 60:
            self.err(where + ".labels", "선 차트의 항목은 60개까지다")
        values = [v for _, vs in series for v in vs]
        ticks = nice_ticks(min(values), max(values))
        lo, hi = ticks[0], ticks[-1]
        width, height, top, bottom = 720, 300, 14, 34
        left = 14 + 7 * max(len(fmt(t)) for t in ticks)
        right = 22 + 7 * max(len(fmt(vs[-1])) for _, vs in series)
        plot_w, plot_h = width - left - right, height - top - bottom

        def x(i):
            return left + plot_w * i / max(len(labels) - 1, 1)

        def y(v):
            return top + plot_h * (1 - (v - lo) / (hi - lo))

        out = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (width, height, html.escape(title, quote=True))]
        for t in ticks:
            out.append('<line class="grid" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/>' % (left, width - right, y(t), y(t)))
            out.append('<text class="tick" x="%d" y="%.1f" text-anchor="end">%s</text>' % (left - 8, y(t) + 4, fmt(t)))
        # 글자 폭을 어림해 라벨이 겹치지 않을 간격으로 건너뛰고, 가장자리에서는 안쪽으로 붙인다
        widths = [text_width(label, 12) for label in labels]
        step = max(1, math.ceil(len(labels) * (max(widths) + 14) / plot_w))
        for i, label in enumerate(labels):
            if i % step == 0:
                half = widths[i] / 2
                anchor = "start" if x(i) - half < 0 else ("end" if x(i) + half > width else "middle")
                out.append('<text class="tick" x="%.1f" y="%d" text-anchor="%s">%s</text>' % (
                    x(i), height - 10, anchor, html.escape(label)))
        ends = sorted(y(vs[-1]) for _, vs in series)
        # 끝 라벨이 겹치면 떼어 놓지 않고 뺀다: 범례와 값 표가 대신한다
        label_ends = all(b - a >= 15 for a, b in zip(ends, ends[1:]))
        for k, (name, vs) in enumerate(series):
            points = " ".join("%.1f,%.1f" % (x(i), y(v)) for i, v in enumerate(vs))
            out.append('<polyline class="line s%d" points="%s"/>' % (k + 1, points))
        for k, (name, vs) in enumerate(series):
            for i, v in enumerate(vs):
                tip = "%s%s: %s%s" % (labels[i], ", " + name if len(series) > 1 else "", fmt(v), unit)
                out.append('<circle class="pt s%d%s" cx="%.1f" cy="%.1f" r="4"><title>%s</title></circle>' % (
                    k + 1, " end" if i == len(vs) - 1 else "", x(i), y(v), html.escape(tip)))
            if label_ends:
                out.append('<text class="end-label" x="%.1f" y="%.1f">%s</text>' % (
                    x(len(vs) - 1) + 10, y(vs[-1]) + 4, fmt(vs[-1])))
        out.append("</svg>")
        return '<div class="plot scroll" tabindex="0">%s</div>' % "".join(out)

    def node(self, item, at):
        if not isinstance(item, dict):
            self.err(at, "label을 가진 객체여야 한다")
            return "", ""
        label = html.escape(self.text(item.get("label"), at + ".label"))
        desc = self.text(item.get("desc"), at + ".desc", required=False)
        return label, '<span>%s</span>' % self.inline(desc, at) if desc else ""

    def block_diagram(self, block, where):
        kind = block.get("kind")
        if not self.one_of(kind, DIAGRAMS):
            self.err(where + ".kind", "%s 중 하나다" % ", ".join(DIAGRAMS))
            return ""
        title = self.text(block.get("title"), where + ".title", required=False)
        head = "<figcaption>%s</figcaption>" % html.escape(title) if title else ""
        body = getattr(self, "diagram_" + kind)(block, where, title)
        return '<figure class="diagram">%s%s</figure>' % (head, body)

    def diagram_flow(self, block, where, title):
        steps = self.items(block, where, "steps")
        if not 2 <= len(steps) <= 8:
            self.err(where + ".steps", "단계는 2개에서 8개까지다")
        rows = []
        for i, item in enumerate(steps):
            label, desc = self.node(item, "%s.steps[%d]" % (where, i))
            rows.append('<li><span class="f-n">%d</span><span class="f-body"><b>%s</b>%s</span></li>' % (i + 1, label, desc))
        # 다섯 단계까지는 가로로, 넘으면 세로로 놓는다
        return '<ol class="flow%s" style="--n:%d">%s</ol>' % (" row" if len(steps) <= 5 else "", len(steps), "".join(rows))

    # ----- Mermaid로 그리는 다이어그램: 여기서는 문법만 만들고 배치는 Mermaid가 한다 -----
    def mermaid(self, source, text_items, name):
        self.uses_mermaid = True
        listing = "".join("<li>%s</li>" % t for t in text_items)
        return ('<div class="mm scroll" tabindex="0" role="img" aria-label="%s"><pre class="mermaid">%s</pre></div>'
                '<noscript><ol class="mm-text">%s</ol></noscript>'
                '<details class="data"><summary>글로 보기</summary><ol>%s</ol></details>') % (
            html.escape(name, quote=True), html.escape("\n".join(source)), listing, listing)

    def graph_parts(self, block, where, shapes, default_shape, node_limit):
        """nodes와 edges를 검증해 (id -> (번호, 모양, 이름, 원본)), 순서, 화살표 목록으로 돌려준다."""
        nodes, order = {}, []
        raw = self.items(block, where, "nodes")
        if not 2 <= len(raw) <= node_limit:
            self.err(where + ".nodes", "노드는 2개에서 %d개까지다" % node_limit)
        for i, item in enumerate(raw):
            at = "%s.nodes[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "id와 label을 가진 객체여야 한다")
                continue
            nid = item.get("id")
            if not isinstance(nid, str) or not SOURCE_ID.match(nid) or nid in nodes:
                self.err(at + ".id", "겹치지 않는 영문, 숫자, -, _ 문자열이어야 한다")
                continue
            shape = item.get("shape", default_shape)
            if not self.one_of(shape, shapes):
                self.err(at + ".shape", "%s 중 하나다" % ", ".join(shapes))
                shape = default_shape
            label = self.text(item.get("label"), at + ".label")
            if len(label) > 40:
                self.err(at + ".label", "40자까지다")
            nodes[nid] = ("n%d" % len(order), shape, label, item)
            order.append(nid)
        edges = []
        raw_edges = block.get("edges", [])
        if not isinstance(raw_edges, list):
            self.err(where + ".edges", "배열이어야 한다")
            raw_edges = []
        for i, item in enumerate(raw_edges):
            at = "%s.edges[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "from과 to를 가진 객체여야 한다")
                continue
            u, v = item.get("from"), item.get("to")
            if not self.one_of(u, nodes) or not self.one_of(v, nodes) or u == v:
                self.err(at, "from과 to는 nodes에 있는 서로 다른 id여야 한다")
                continue
            label = self.text(item.get("label"), at + ".label", required=nodes[u][1] == "decision")
            if len(label) > 16:
                self.err(at + ".label", "16자까지다")
            edges.append((u, v, label, self.flag(item.get("dashed"), at + ".dashed")))
        return nodes, order, edges

    def flag(self, value, where):
        if value not in (None, True, False):
            self.err(where, "true 또는 false여야 한다")
        return value is True

    @staticmethod
    def flow(direction, connected):
        """방향 줄들. 좁은 화면에서 쓸 방향이 다르면 템플릿이 읽는 표시를 붙인다.
        화살표로 이어진 것은 위에서 아래로, 이어지지 않은 것은 방향과 엇갈리게 놓이므로 LR이어야 세로로 쌓인다."""
        narrow = "TD" if connected else "LR"
        return [direction] if narrow == direction else [direction, "%% narrow " + narrow]

    def direction(self, block, where, default):
        value = block.get("direction", default)
        if not self.one_of(value, ("TD", "LR")):
            self.err(where + ".direction", "TD(위에서 아래), LR(왼쪽에서 오른쪽) 중 하나다")
            return default
        return value

    def edge_lines(self, nodes, edges):
        lines = []
        for u, v, label, dashed in edges:
            arrow = "-.->" if dashed else "-->"
            lines.append('  %s %s%s %s' % (nodes[u][0], arrow, '|"%s"|' % mm_text(label) if label else "", nodes[v][0]))
        return lines

    def edge_texts(self, nodes, edges):
        return ["%s 다음 %s%s" % (html.escape(nodes[u][2]), html.escape(nodes[v][2]), " (%s)" % html.escape(label) if label else "")
                for u, v, label, _ in edges]

    def diagram_flowchart(self, block, where, title):
        before = len(self.errors)
        nodes, order, edges = self.graph_parts(block, where, ("start", "end", "step", "decision"), "step", 24)
        if not edges:
            self.err(where + ".edges", "화살표가 하나 이상 있어야 한다")
        for nid in order:
            if nodes[nid][1] == "decision" and sum(1 for u, _, _, _ in edges if u == nid) < 2:
                self.err(where, "판단 노드 %s에서 나가는 화살표가 2개 이상이어야 한다" % nid)
        direction = self.direction(block, where, "TD")
        if len(self.errors) > before:
            return ""
        lines = ["flowchart " + self.flow(direction, True)[0]] + self.flow(direction, True)[1:]
        for nid in order:
            key, shape, label, _ = nodes[nid]
            lines.append("  " + key + MM_SHAPES[shape] % mm_text(label))
        return self.mermaid(lines + self.edge_lines(nodes, edges), self.edge_texts(nodes, edges), title or "순서도")

    def diagram_component(self, block, where, title):
        before = len(self.errors)
        nodes, order, edges = self.graph_parts(block, where, ("box", "db", "actor", "external"), "box", 24)
        groups, group_order = {}, []
        raw = block.get("groups", [])
        if not isinstance(raw, list) or len(raw) > 8:
            self.err(where + ".groups", "8개까지의 배열이어야 한다")
            raw = []
        for i, item in enumerate(raw):
            at = "%s.groups[%d]" % (where, i)
            gid = item.get("id") if isinstance(item, dict) else None
            if not isinstance(gid, str) or not SOURCE_ID.match(gid) or gid in groups or gid in nodes:
                self.err(at + ".id", "노드나 다른 묶음과 겹치지 않는 영문, 숫자, -, _ 문자열이어야 한다")
                continue
            label = self.text(item.get("label"), at + ".label")
            if len(label) > 30:
                self.err(at + ".label", "30자까지다")
            groups[gid] = ("g%d" % len(group_order), label, item.get("parent"))
            group_order.append(gid)
        for gid in group_order:  # 묶음 안의 묶음은 3단계까지
            depth, cur, seen = 1, groups[gid][2], {gid}
            while cur is not None:
                if not self.one_of(cur, groups) or cur in seen:
                    self.err("%s.groups(%s).parent" % (where, gid), "groups에 있는 다른 묶음이어야 하고, 서로를 품을 수 없다")
                    break
                seen.add(cur)
                depth, cur = depth + 1, groups[cur][2]
            if depth > 3:
                self.err("%s.groups(%s)" % (where, gid), "묶음은 3단계까지 겹칠 수 있다")
        member = {}
        for nid in order:
            group = nodes[nid][3].get("group")
            if group is not None and not self.one_of(group, groups):
                self.err("%s.nodes(%s).group" % (where, nid), "groups에 있는 id여야 한다")
            member[nid] = group if self.one_of(group, groups) else None
        for gid in group_order:
            if not any(member[n] == gid for n in order) and not any(groups[g][2] == gid for g in group_order):
                self.err("%s.groups(%s)" % (where, gid), "묶음에는 노드나 다른 묶음이 하나 이상 들어 있어야 한다")
        direction = self.direction(block, where, "LR")
        if len(self.errors) > before:
            return ""

        def inside(nid, gid):
            at = member[nid]
            while at is not None and at != gid:
                at = groups[at][2]
            return at == gid

        def connected(gid):
            return any(inside(end, gid) for u, v, _, _ in edges for end in (u, v))

        def emit(parent, indent):
            out = []
            for nid in order:
                if member[nid] == parent:
                    key, shape, label, _ = nodes[nid]
                    out.append(indent + key + MM_SHAPES[shape] % mm_text(label))
            for gid in group_order:
                if groups[gid][2] == parent:
                    out.append('%ssubgraph %s["%s"]' % (indent, groups[gid][0], mm_text(groups[gid][1])))
                    way = self.flow(direction, connected(gid))
                    out.append("%s  direction %s" % (indent, way[0]))
                    out.extend(indent + "  " + extra for extra in way[1:])
                    out.extend(emit(gid, indent + "  "))
                    out.append(indent + "end")
            return out

        texts = ["%s: %s" % (html.escape(groups[g][1]), ", ".join(html.escape(nodes[n][2]) for n in order if member[n] == g) or "비어 있음")
                 for g in group_order]
        way = self.flow(direction, bool(edges))
        lines = ["flowchart " + way[0]] + way[1:] + emit(None, "  ") + self.edge_lines(nodes, edges)
        return self.mermaid(lines, texts + self.edge_texts(nodes, edges), title or "컴포넌트 다이어그램")

    def diagram_sequence(self, block, where, title):
        before = len(self.errors)
        people, order = {}, []
        raw = self.items(block, where, "participants")
        if not 2 <= len(raw) <= 8:
            self.err(where + ".participants", "참여자는 2명에서 8명까지다")
        for i, item in enumerate(raw):
            at = "%s.participants[%d]" % (where, i)
            pid = item.get("id") if isinstance(item, dict) else None
            if not isinstance(pid, str) or not SOURCE_ID.match(pid) or pid in people:
                self.err(at + ".id", "겹치지 않는 영문, 숫자, -, _ 문자열이어야 한다")
                continue
            label = self.text(item.get("label"), at + ".label")
            if len(label) > 20:
                self.err(at + ".label", "20자까지다")
            people[pid] = ("p%d" % len(order), label)
            order.append(pid)
        lines = ["sequenceDiagram"] + ["  participant %s as %s" % (people[p][0], mm_text(people[p][1])) for p in order]
        if self.flag(block.get("numbered"), where + ".numbered"):
            lines.insert(1, "  autonumber")
        texts = []
        messages = self.items(block, where, "messages")
        if len(messages) > 30:
            self.err(where + ".messages", "30개까지다")
        for i, item in enumerate(messages):
            at = "%s.messages[%d]" % (where, i)
            if not isinstance(item, dict):
                self.err(at, "객체여야 한다")
                continue
            text = self.text(item.get("text"), at + ".text")
            if len(text) > 40:
                self.err(at + ".text", "40자까지다")
            kind = item.get("kind", "call")
            if kind == "note":
                over = item.get("over")
                if not isinstance(over, list) or not 1 <= len(over) <= 2 or not all(self.one_of(o, people) for o in over):
                    self.err(at + ".over", "participants에 있는 id 한두 개의 배열이어야 한다")
                    continue
                # 메모 상자의 폭은 글 길이와 상관없이 정해져 있어서, 긴 글은 Mermaid가 줄을 바꾸게 한다
                lines.append("  Note over %s: wrap: %s" % (",".join(people[o][0] for o in over), mm_text(text)))
                texts.append("(%s) %s" % (", ".join(html.escape(people[o][1]) for o in over), html.escape(text)))
                continue
            if not self.one_of(kind, ("call", "reply")):
                self.err(at + ".kind", "call, reply, note 중 하나다")
                continue
            u, v = item.get("from"), item.get("to")
            if not self.one_of(u, people) or not self.one_of(v, people):
                self.err(at, "from과 to는 participants에 있는 id여야 한다")
                continue
            lines.append("  %s%s%s: %s" % (people[u][0], "-->>" if kind == "reply" else "->>", people[v][0], mm_text(text)))
            texts.append("%s가 %s에게: %s%s" % (html.escape(people[u][1]), html.escape(people[v][1]), html.escape(text),
                                              " (응답)" if kind == "reply" else ""))
        if len(self.errors) > before:
            return ""
        return self.mermaid(lines, texts, title or "시퀀스 다이어그램")

    def diagram_tree(self, block, where, title):
        count = [0]

        def walk(item, at, depth):
            count[0] += 1
            label, desc = self.node(item, at)
            children = item.get("children") if isinstance(item, dict) else None
            inner = ""
            if children is not None:
                if not isinstance(children, list):
                    self.err(at + ".children", "배열이어야 한다")
                elif children and depth >= 4:
                    self.err(at + ".children", "계층은 4단계까지다")
                elif children:
                    inner = "<ul>%s</ul>" % "".join(
                        walk(c, "%s.children[%d]" % (at, i), depth + 1) for i, c in enumerate(children))
            return '<li><span class="t-node"><b>%s</b>%s</span>%s</li>' % (label, desc, inner)

        body = walk(block.get("root"), where + ".root", 1)
        if count[0] > 40:
            self.err(where, "계층의 항목은 40개까지다")
        return '<ul class="tree">%s</ul>' % body

    def diagram_timeline(self, block, where, title):
        rows = []
        for i, item in enumerate(self.items(block, where)):
            at = "%s.items[%d]" % (where, i)
            label, desc = self.node(item, at)
            when = self.text(item.get("when") if isinstance(item, dict) else None, at + ".when")
            status = item.get("status") if isinstance(item, dict) else None
            if status is not None and not self.one_of(status, STATUS):
                self.err(at + ".status", "done, doing, todo 중 하나다")
                status = None
            mark = ' class="%s"' % status if status else ""
            state = '<span class="sr">(%s)</span>' % STATUS[status] if status else ""
            rows.append('<li%s><span class="tl-when">%s</span><span class="tl-body"><b>%s</b>%s%s</span></li>' % (
                mark, html.escape(when), label, state, desc))
        return '<ol class="timeline">%s</ol>' % "".join(rows)

    # ----- 문서 -----
    def sources(self):
        sources = self.data.get("sources") or []
        if not isinstance(sources, list):
            self.err("sources", "배열이어야 한다")
            return []
        rows = []
        for i, src in enumerate(sources):
            at = "sources[%d]" % i
            if not isinstance(src, dict):
                self.err(at, "객체여야 한다")
                continue
            sid = src.get("id")
            if not isinstance(sid, str) or not SOURCE_ID.match(sid):
                self.err(at + ".id", "영문, 숫자, -, _ 로 된 문자열이어야 한다")
                continue
            if sid in self.source_no:
                self.err(at + ".id", "id %s가 중복된다" % sid)
                continue
            self.source_no[sid] = len(self.source_no) + 1
            rows.append((sid, src, at))
        return rows

    def source_item(self, sid, src, at):
        title = html.escape(self.text(src.get("title"), at + ".title"))
        meta = [html.escape(self.text(src.get(k), "%s.%s" % (at, k), required=False))
                for k in ("author", "publisher", "date")]
        meta = [m for m in meta if m]
        url = self.text(src.get("url"), at + ".url", required=False)
        if url and not re.match(r"^https?://\S+$", url):
            self.err(at + ".url", "http:// 또는 https:// 로 시작하는 주소여야 한다")
            url = ""
        accessed = self.text(src.get("accessed"), at + ".accessed", required=False)
        if url:
            link = '<a href="%s" rel="noopener noreferrer">%s</a>' % (html.escape(url, quote=True), html.escape(url))
            meta.append(link + (" (확인일 %s)" % html.escape(accessed) if accessed else ""))
        note = self.text(src.get("note"), at + ".note", required=False)
        parts = ['<span class="s-title">%s</span>' % title]
        if meta:
            parts.append('<span class="s-meta">%s</span>' % ", ".join(meta))
        if note:
            parts.append('<span class="s-note">%s</span>' % html.escape(note))
        return '<li id="src-%s">%s</li>' % (sid, "".join(parts))

    def plan(self, chapters, order):
        """챕터가 종류별 구성 순서를 지키는지 본다."""
        index = {role: i for i, (role, _, _, _) in enumerate(order)}
        seen, last = {}, -1
        for i, ch in enumerate(chapters):
            role = ch.get("role") if isinstance(ch, dict) else None
            at = "chapters[%d]" % i
            if not self.one_of(role, index):
                self.err(at + ".role", "%s 중 하나여야 한다" % ", ".join(r for r, _, _, _ in order))
                continue
            if index[role] < last:
                self.err(at + ".role", "%s는 %s보다 앞에 와야 한다" % (role, order[last][0]))
            last = max(last, index[role])
            seen[role] = seen.get(role, 0) + 1
        for role, label, required, many in order:
            if required and role not in seen:
                self.err("chapters", "필수 챕터 %s(%s)가 없다" % (role, label))
            if not many and seen.get(role, 0) > 1:
                self.err("chapters", "%s(%s) 챕터는 하나만 쓴다" % (role, label))

    def mermaid_script(self):
        if not self.uses_mermaid:
            return ""
        try:
            with open(MERMAID, encoding="utf-8") as f:
                library = f.read()
        except OSError as e:
            sys.exit("Mermaid 파일을 읽지 못했다 (스킬 폴더의 assets/vendor가 빠졌는지 확인한다): %s" % e)
        if MERMAID_VERSION not in library:
            sys.exit("assets/vendor/mermaid.tiny.js가 %s 판이 아니다. build.py의 MERMAID_VERSION과 맞춘다" % MERMAID_VERSION)
        return '<script data-mermaid="%s">%s</script>' % (MERMAID_VERSION, library)

    def render(self):
        d = self.data
        if not isinstance(d, dict):
            self.err("report", "최상위는 객체여야 한다")
            return {}
        kind = d.get("kind")
        if not self.one_of(kind, KINDS):
            self.err("kind", "%s 중 하나여야 한다" % ", ".join(sorted(KINDS)))
            return {}
        kind_label, order = KINDS[kind]
        labels = {role: label for role, label, _, _ in order}
        title = self.text(d.get("title"), "title")
        subtitle = self.text(d.get("subtitle"), "subtitle", required=False)
        date = self.text(d.get("date"), "date")
        if date and not DATE.match(date):
            self.err("date", "YYYY-MM-DD 형식이어야 한다")
        authors = d.get("authors")
        if not isinstance(authors, list) or not authors:
            self.err("authors", "비어 있지 않은 배열이어야 한다")
            authors = []
        authors = [self.text(a, "authors[%d]" % i) for i, a in enumerate(authors)]
        source_rows = self.sources()
        if kind in SOURCES_REQUIRED and not source_rows:
            self.err("sources", "%s 문서는 출처가 하나 이상 있어야 한다" % kind_label)
        summary = self.paragraphs(self.text(d.get("summary"), "summary"), "summary")

        chapters = d.get("chapters")
        if not isinstance(chapters, list) or not chapters:
            self.err("chapters", "비어 있지 않은 배열이어야 한다")
            chapters = []
        self.plan(chapters, order)

        total = len(chapters) + 1 + (1 if source_rows else 0)
        toc, sections, outline = [], [], []

        def add(number, cid, name, role_label, body, anchors):
            subs = "".join('<li><a href="#%s">%s</a></li>' % (a, html.escape(t)) for a, t in anchors)
            toc.append('        <li><a href="#%s"><span class="num">%02d</span><span>%s</span></a>%s</li>' % (
                cid, number, html.escape(name), '<ol class="sub">%s</ol>' % subs if subs else ""))
            sections.append('      <section class="chapter" id="%s" data-title="%s" aria-labelledby="%s-t">\n%s\n      </section>'
                            % (cid, html.escape(name, quote=True), cid, body))
            if number > 1:
                outline.append('<li><a href="#%s"><span class="num">%02d</span><span>%s</span>%s</a></li>' % (
                    cid, number, html.escape(name),
                    '<span class="role">%s</span>' % html.escape(role_label) if role_label != name else ""))

        rendered = []
        for i, ch in enumerate(chapters):
            at = "chapters[%d]" % i
            if not isinstance(ch, dict):
                self.err(at, "객체여야 한다")
                continue
            role_label = labels[ch["role"]] if self.one_of(ch.get("role"), labels) else ""
            name = self.text(ch.get("title"), at + ".title", required=False) or role_label
            cid = "ch-%d" % (i + 2)
            anchors = []
            blocks = ch.get("blocks")
            if not isinstance(blocks, list) or not blocks:
                self.err(at + ".blocks", "비어 있지 않은 배열이어야 한다")
                blocks = []
            if ch.get("role") == "check" and not any(isinstance(b, dict) and b.get("type") == "check" for b in blocks):
                self.err(at + ".blocks", "스스로 점검 챕터에는 check 블록이 하나 이상 있어야 한다")
            content = "\n".join(self.block(b, "%s.blocks[%d]" % (at, j), anchors, cid) for j, b in enumerate(blocks))
            eyebrow = '<p class="eyebrow"><span class="n"><b>%02d</b> / %02d</span><span>%s</span></p>' % (
                i + 2, total, html.escape(role_label))
            body = '%s\n<h2 id="%s-t" tabindex="-1">%s</h2>\n%s' % (eyebrow, cid, html.escape(name), content)
            rendered.append((i + 2, cid, name, role_label, body, anchors))

        source_section = None
        if source_rows:
            cid = "ch-%d" % total
            listing = "\n".join(self.source_item(*row) for row in source_rows)
            body = ('<p class="eyebrow"><span class="n"><b>%02d</b> / %02d</span></p>\n<h2 id="%s-t" tabindex="-1">출처</h2>\n'
                    '<ol class="sources">\n%s\n</ol>') % (total, total, cid, listing)
            source_section = (total, cid, "출처", "출처", body, [])

        byline = ['<li><b>작성</b>%s</li>' % html.escape(", ".join(authors)), '<li><b>날짜</b>%s</li>' % html.escape(date)]
        for item in rendered + ([source_section] if source_section else []):
            add(*item)
        cover = ('<p class="eyebrow"><span class="n"><b>01</b> / %02d</span><span>%s</span></p>\n<h1 id="ch-1-t" tabindex="-1">%s</h1>\n%s'
                 '<ul class="byline">%s</ul>\n<div class="summary"><span class="label">요약</span>%s</div>\n'
                 '<ol class="outline" id="outline">%s</ol>') % (
            total, html.escape(kind_label), html.escape(title),
            '<p class="subtitle">%s</p>\n' % html.escape(subtitle) if subtitle else "",
            "".join(byline), summary, "".join(outline))
        toc.insert(0, '        <li><a href="#ch-1"><span class="num">01</span><span>개요</span></a></li>')
        sections.insert(0, '      <section class="chapter" id="ch-1" data-title="개요" aria-labelledby="ch-1-t">\n%s\n      </section>' % cover)

        return {
            "META": "kind=%s;chapters=%d;sources=%d" % (kind, total, len(source_rows)),
            "TITLE": html.escape(title),
            "KIND": html.escape(kind_label),
            "TOC": "\n".join(toc),
            "CHAPTERS": "\n".join(sections),
            "MERMAID": self.mermaid_script(),
        }


def bake_drawings(page):
    """Mermaid 그림을 미리 그려 넣는다. (문서, 알릴 말)을 돌려준다. 브라우저가 없으면 문서를 그대로 둔다."""
    sys.path.insert(0, HERE)
    import bake
    try:
        page, count = bake.bake(page)
    except bake.Unavailable as e:
        return page, ("그림: Mermaid를 내장했다 (약 2.9MB). 미리 그리지 못한 이유: %s. "
                      "스크립트가 꺼진 곳(iOS 미리보기 등)에서는 그림 대신 글 목록이 보인다" % e)
    except Exception as e:  # 미리 그리지 못해도 문서는 나와야 한다
        return page, "그림: Mermaid를 내장했다 (약 2.9MB). 미리 그리다 멈췄다: %s" % (str(e).splitlines() or [type(e).__name__])[0]
    return page, "그림: %d개를 미리 그려 넣었다 (Mermaid 없이 보인다)" % count


def main():
    args = [a for a in sys.argv[1:] if a != "--no-bake"]
    if len(args) != 2:
        print(__doc__)
        sys.exit(2)
    src, out = args
    try:
        with open(src, encoding="utf-8-sig") as f:
            raw = f.read()
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        sys.exit("report.json을 읽지 못했다: %s" % e)
    if "\ufffd" in raw:
        at = raw.index("\ufffd")
        print("ERRORS:\n - report.json에 깨진 글자(U+FFFD)가 %d개 있다. 원래 글자로 고친다. 처음 나온 곳: %r"
              % (raw.count("\ufffd"), raw[max(0, at - 12):at + 6]))
        sys.exit(1)

    report = Report(data, os.path.dirname(os.path.abspath(src)))
    parts = report.render()
    if report.errors:
        print("ERRORS:")
        for e in report.errors:
            print(" - " + e)
        sys.exit(1)

    with open(TEMPLATE, encoding="utf-8") as f:
        template = f.read()
    missing = [k for k in parts if "<!--__%s__-->" % k not in template]
    if missing:
        sys.exit("템플릿에 자리가 없다: %s" % ", ".join(missing))
    page = re.sub(r"<!--__([A-Z]+)__-->", lambda m: parts[m.group(1)], template)
    drawing_note = ""
    if report.uses_mermaid:
        if "--no-bake" in sys.argv:
            drawing_note = "그림: Mermaid를 내장했다 (약 2.9MB, --no-bake)"
        else:
            page, drawing_note = bake_drawings(page)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)

    unused = [sid for sid in report.source_no if sid not in report.cited]
    print("wrote %s (%s bytes, %s)" % (out, format(os.path.getsize(out), ","), parts["META"]))
    if drawing_note:
        print(drawing_note)
    if unused:
        print("본문에서 인용하지 않은 출처: %s (출처 챕터에는 표시된다)" % ", ".join(unused))


if __name__ == "__main__":
    main()
