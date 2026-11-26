#!/usr/bin/env python3
"""빌드된 보고서 HTML 정적 검증. 사용: python3 scripts/verify.py 출력파일.html [report.json]
검사: 인코딩(UTF-8, 깨진 글자), 남은 템플릿 자리, 챕터 수와 사이드바 항목 수, 출처 수, 인용과 내부 링크의 대상,
      외부 리소스 0개(출처 링크는 허용), 빈 이미지, 스크립트 문법(node 있으면). report.json을 주면 그 인코딩도 본다.
종료 코드 0 = 통과.
"""
import collections
import re
import shutil
import subprocess
import sys
import tempfile


STRIP_SCRIPTS = (r"(<script\b[^>]*>).*?(</script>)", r"\1\2")


def misread(run):
    """UTF-8 글을 CP949나 CP1252로 잘못 읽은 꼴이면 원래 글을 돌려준다. 되돌렸을 때 말이 되는 것만 센다."""
    try:
        fixed = run.encode("cp949").decode("utf-8")
        if any("\uac00" <= c <= "\ud7a3" for c in fixed):
            return fixed
    except UnicodeError:
        pass
    try:
        raw = b"".join(bytes([ord(c)]) if ord(c) < 256 else c.encode("cp1252") for c in run)
        fixed = raw.decode("utf-8")
    except UnicodeError:
        return ""
    return fixed if any("\uac00" <= c <= "\ud7a3" or "\u00c0" <= c <= "\u00ff" for c in fixed) else ""


def read_utf8(path, errs, bom_ok=False):
    """(글, UTF-8로 읽혔는지)를 돌려준다. 읽지 못하면 errs에 적는다."""
    name = path.replace("\\", "/").split("/")[-1]
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        errs.append("%s: 읽지 못했다 (%s)" % (name, e))
        return "", False
    if raw.startswith(b"\xef\xbb\xbf"):
        if not bom_ok:
            errs.append("%s: 파일 맨 앞에 BOM이 있다. BOM 없는 UTF-8로 저장한다" % name)
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        errs.append("%s: UTF-8이 아니다 (%d번째 바이트). UTF-8로 다시 저장한다" % (name, e.start))
        return raw.decode("utf-8", "replace"), False
    return text, True


def broken_text(name, text, errs):
    if "\ufffd" in text:
        at = text.index("\ufffd")
        errs.append("%s: 깨진 글자(U+FFFD)가 %d개 있다. 처음 나온 곳: %r" % (name, text.count("\ufffd"), text[max(0, at - 12):at + 6]))
    hits = [(run, fixed) for run, fixed in ((r, misread(r)) for r in re.findall(r"[^\x00-\x7f]{2,}", text)) if fixed]
    if len(hits) >= 3:
        errs.append("%s: 인코딩이 꼬인 흔적이 %d곳 있다. 예: %r (원래 글자: %r)" % (name, len(hits), hits[0][0][:12], hits[0][1][:12]))


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        sys.exit(2)
    errs = []
    h, decoded = read_utf8(sys.argv[1], errs)
    body = re.sub(*STRIP_SCRIPTS, h, flags=re.S)  # 내장한 스크립트 안의 글자는 검사에서 뺀다
    if decoded:
        broken_text("HTML", body, errs)
    if not re.search(r'<meta charset="utf-8">', h[:2000], re.I):
        errs.append("HTML: 앞부분에 <meta charset=\"utf-8\">이 없다")
    if len(sys.argv) == 3:
        source, decoded = read_utf8(sys.argv[2], errs, bom_ok=True)  # build.py도 BOM을 받는다
        if decoded:
            broken_text("report.json", source, errs)
    encoding_ok = not errs

    if not h.lstrip().lower().startswith("<!doctype html>"):
        errs.append("첫 줄이 <!doctype html>이 아니다")
    left = re.findall(r"<!--__[A-Z]+__-->", h)
    if left:
        errs.append("채워지지 않은 템플릿 자리: %s" % ", ".join(sorted(set(left))))

    m = re.search(r'<meta name="gills-report" content="kind=(\w+);chapters=(\d+);sources=(\d+)">', h)
    if not m:
        errs.append("gills-report 메타 정보가 없다 (build.py로 만든 파일이 아니다)")
        kind, want_chapters, want_sources = "?", -1, -1
    else:
        kind, want_chapters, want_sources = m.group(1), int(m.group(2)), int(m.group(3))

    chapters = re.findall(r'<section class="chapter" id="(ch-\d+)"', h)
    toc = re.findall(r'^        <li><a href="#(ch-\d+)">', h, re.M)
    sources = re.findall(r'<li id="(src-[A-Za-z0-9_-]+)">', h)
    if m:
        if len(chapters) != want_chapters:
            errs.append("챕터 수가 다르다: 메타 %d, 실제 %d" % (want_chapters, len(chapters)))
        if len(sources) != want_sources:
            errs.append("출처 수가 다르다: 메타 %d, 실제 %d" % (want_sources, len(sources)))
    if chapters != toc:
        errs.append("사이드바 항목과 챕터가 맞지 않는다")
    if len(set(chapters)) != len(chapters):
        errs.append("챕터 id가 중복된다")

    # 내장한 스크립트(Mermaid) 안의 글자를 문서의 태그로 잘못 세지 않게 스크립트 내용은 빼고 본다
    h_full, h = h, body
    ids = set(re.findall(r'\sid="([^"]+)"', h))
    dangling = sorted({t for t in re.findall(r'href="#([^"]+)"', h) if t not in ids})
    if dangling:
        errs.append("대상이 없는 내부 링크: %s" % ", ".join(dangling))
    cites = set(re.findall(r'<sup class="cite"><a href="#(src-[A-Za-z0-9_-]+)"', h))

    # 출처의 <a href>는 눌러야 열리므로 허용하고, 페이지가 스스로 불러오는 것만 센다
    external = re.findall(r'<(?:script|img|iframe|video|audio|source|embed)\b[^>]*\ssrc="(?!data:)[^"]*"', h)
    external += re.findall(r"<link\b[^>]*>", h)
    # 본문에 적힌 CSS 예시를 잡지 않도록 <style> 안에서만 본다
    for css in re.findall(r"<style\b[^>]*>(.*?)</style>", h, re.S):
        external += re.findall(r"@import[^;]*;|url\(\s*['\"]?(?!data:)[a-z]+:[^)]*\)", css)
    if external:
        errs.append("외부 리소스를 불러온다(오프라인에서 깨진다): %s" % external[:3])
    drawings, library = len(re.findall(r'<pre class="mermaid">', h)), re.search(r'<script data-mermaid="([^"]+)">', h)
    if drawings and not library:
        errs.append("Mermaid 그림이 있는데 Mermaid가 내장되지 않았다")
    if library and not drawings:
        errs.append("Mermaid 그림이 없는데 Mermaid가 내장되어 있다 (파일만 커진다)")
    # 미리 그려 넣은 그림: 화살촉이 빠지지 않게 id가 겹치지 않아야 하고, 그림 안에 실행되는 것이 없어야 한다
    baked = re.findall(r'<div class="mm-(?:wide|narrow)">(<svg\b.*?</svg>)</div>', h, re.S)
    if baked:
        if len(baked) != 2 * len(re.findall(r'<div class="mm-wide">', h)):
            errs.append("미리 그린 그림의 넓은 판과 좁은 판의 수가 맞지 않는다")
        twice = sorted(i for i, n in collections.Counter(re.findall(r'\sid="([^"]+)"', h)).items() if n > 1)
        if twice:
            errs.append("id가 겹친다: %s" % ", ".join(twice[:5]))
        for svg in baked:
            own = set(re.findall(r'\sid="([^"]+)"', svg))
            lost = sorted({t for t in re.findall(r"url\(#([^)]+)\)", svg) if t not in own})
            if lost:
                errs.append("그림 안에서 가리키는 대상이 없다 (화살촉이 빠진다): %s" % ", ".join(lost[:3]))
            if re.search(r"<script\b|<[^>]*\son[a-z]+\s*=|<[^>]*(?:href|src)\s*=\s*[\"']?\s*javascript:", svg, re.I):
                errs.append("미리 그린 그림 안에 스크립트가 있다")
    if re.search(r'<img src=""', h):
        errs.append("내용이 비어 있는 이미지가 있다")

    print("인코딩 %s | 확인한 파일 %d개" % ("UTF-8 확인" if encoding_ok else "문제 있음", len(sys.argv) - 1))
    print("종류 %s | 챕터 %d | 출처 %d (본문 인용 %d) | 크기 %s bytes"
          % (kind, len(chapters), len(sources), len(cites), format(len(h_full.encode("utf-8")), ",")))

    if shutil.which("node"):
        js = re.findall(r"<script>(.*?)</script>", h_full, re.S)
        if js:
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                f.write(js[-1])
                path = f.name
            r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
            if r.returncode:
                errs.append("JS 문법 오류: " + r.stderr.strip()[:200])
            else:
                print("JS 문법 OK")

    if errs:
        print("ERRORS:")
        for e in errs:
            print(" - " + e)
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
