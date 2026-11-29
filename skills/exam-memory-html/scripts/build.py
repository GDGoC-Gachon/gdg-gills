#!/usr/bin/env python3
"""deck.json (+ 조각 파일) + assets/template.html -> 단일 오프라인 HTML.

사용:  python3 scripts/build.py deck.json [조각.json ...] -o 출력파일.html

deck.json: meta, units, tabs를 가진 본체. tabs의 items는 비워 둬도 된다.
조각.json: {"<탭 id>": [항목, ...], ...} 꼴. 같은 id의 탭 items 뒤에 이어 붙인다.
           자료가 많을 때 단원별로 나눠 쓰기 위한 것이다. "units" 키가 있으면 단원 목록에 더한다.
표준 라이브러리만 쓴다. 네트워크 불필요.
"""
import json, os, re, sys

# 콘솔이 cp949여도 찍지 못하는 글자 때문에 멈추지 않게 한다
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(os.path.dirname(HERE), "assets", "template.html")


def load(path):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        sys.exit(f"{path}: JSON 문법 오류 (줄 {e.lineno}, 칸 {e.colno}): {e.msg}")


def main():
    argv = sys.argv[1:]
    if "-o" not in argv or argv.index("-o") + 1 >= len(argv):
        print(__doc__); sys.exit(2)
    i = argv.index("-o")
    out_path = argv[i + 1]
    srcs = argv[:i] + argv[i + 2:]
    if not srcs:
        print(__doc__); sys.exit(2)

    deck = load(srcs[0])
    for k in ("meta", "tabs"):
        if k not in deck:
            sys.exit(f"{srcs[0]}: 본체에 {k}가 없습니다.")
    deck.setdefault("units", [])
    tabs = {t.get("id"): t for t in deck["tabs"]}
    for t in deck["tabs"]:
        t.setdefault("items", [])
    for p in srcs[1:]:
        part = load(p)
        if not isinstance(part, dict):
            sys.exit(f"{p}: 조각은 {{\"탭 id\": [항목...]}} 꼴이어야 합니다.")
        for k, items in part.items():
            if k == "units":
                deck["units"].extend(items); continue
            if k not in tabs:
                sys.exit(f"{p}: 탭 id '{k}'가 본체에 없습니다. 본체의 탭: {sorted(map(str, tabs))}")
            if not isinstance(items, list):
                sys.exit(f"{p}: '{k}'의 값은 배열이어야 합니다.")
            tabs[k]["items"].extend(items)

    # 코드의 탭 문자는 폭이 기기마다 달라 공백 4칸으로 바꾼다
    for t in deck["tabs"]:
        for it in t["items"]:
            if isinstance(it, dict) and isinstance(it.get("code"), str):
                it["code"] = it["code"].replace("\t", "    ").strip("\n")

    # JSON에서 <는 문자열 안에만 나온다. 전부 이스케이프해 두면 항목에 </script>나 <!-- <script>가 있어도 블록이 끊기지 않는다.
    data = json.dumps(deck, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    s = open(TEMPLATE, encoding="utf-8").read()
    s, n = re.subn(r'(<script id="deck" type="application/json">)(.*?)(</script>)',
                   lambda m: m.group(1) + "\n" + data + "\n" + m.group(3), s, count=1, flags=re.S)
    if n != 1:
        sys.exit("템플릿에서 deck 블록을 찾지 못했습니다.")
    meta = deck["meta"]
    title = " ".join(x for x in (meta.get("course"), meta.get("exam"), "암기") if x)
    s = s.replace("<title>암기 덱</title>", "<title>%s</title>" % title.replace("&", "&amp;").replace("<", "&lt;"), 1)

    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    counts = ", ".join("%s %d" % (t.get("label", t.get("id")), len(t["items"])) for t in deck["tabs"])
    print(f"wrote {out_path} ({os.path.getsize(out_path):,} bytes) | 단원 {len(deck['units'])} | {counts}")


if __name__ == "__main__":
    main()
