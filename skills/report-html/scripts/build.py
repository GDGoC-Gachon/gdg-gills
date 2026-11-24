#!/usr/bin/env python3
"""report.json + assets/template.html -> 단일 오프라인 HTML.

사용:  python3 scripts/build.py report.json 출력파일.html
형식은 references/report-schema.md. 내용에 문제가 있으면 전부 모아 알리고 1로 끝난다.
"""
import base64
import html
import json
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
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
               ".webp": "image/webp", ".svg": "image/svg+xml"}
IMAGE_LIMIT = 5 * 1024 * 1024
SOURCE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
# 굵게는 영문, 숫자에 붙은 **를 제외한다: 2**10 같은 연산자를 지우지 않기 위해서다
INLINE = re.compile(r"(`[^`\n]+`|(?<![A-Za-z0-9])\*\*[^*\n]+\*\*(?![A-Za-z0-9])|\[\^[^\]\s]+\])")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Report:
    def __init__(self, data, base_dir):
        self.data = data
        self.base_dir = base_dir
        self.errors = []
        self.source_no = {}
        self.cited = set()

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
                 '<ol class="outline">%s</ol>') % (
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
        }


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    src, out = sys.argv[1], sys.argv[2]
    try:
        with open(src, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        sys.exit("report.json을 읽지 못했다: %s" % e)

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
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)

    unused = [sid for sid in report.source_no if sid not in report.cited]
    print("wrote %s (%s bytes, %s)" % (out, format(os.path.getsize(out), ","), parts["META"]))
    if unused:
        print("본문에서 인용하지 않은 출처: %s (출처 챕터에는 표시된다)" % ", ".join(unused))


if __name__ == "__main__":
    main()
