#!/usr/bin/env python3
"""빌드된 보고서 HTML 정적 검증. 사용: python3 scripts/verify.py 출력파일.html
검사: 남은 템플릿 자리, 챕터 수와 사이드바 항목 수, 출처 수, 인용과 내부 링크의 대상,
      외부 리소스 0개(출처 링크는 허용), 빈 이미지, 스크립트 문법(node 있으면).
종료 코드 0 = 통과.
"""
import re
import shutil
import subprocess
import sys
import tempfile


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as f:
        h = f.read()
    errs = []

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
    h_full, h = h, re.sub(r"(<script\b[^>]*>).*?(</script>)", r"\1\2", h, flags=re.S)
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
    if re.search(r'<img src=""', h):
        errs.append("내용이 비어 있는 이미지가 있다")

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
