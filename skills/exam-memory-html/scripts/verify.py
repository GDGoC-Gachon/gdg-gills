#!/usr/bin/env python3
"""빌드된 암기 덱 HTML 정적 검증. 사용: python3 scripts/verify.py 출력파일.html

ERRORS (고쳐야 함): JSON 파싱, 탭 수와 type, id 중복, 단원 참조, 필수 필드, source 누락,
    같은 묶음 안 질문 중복, 4지선다 보기 부족, 표의 행 길이, 금지 문자(em dash, 가운뎃점),
    마크다운 흔적, 외부 URL, 스크립트 문법(node 있으면).
WARNINGS (확인만): 폭이 넓은 코드, 너무 긴 단답, 항목이 없는 단원, 한쪽으로 쏠린 분량.
종료 코드 0 = 통과(경고는 있어도 통과).
"""
import json, re, shutil, subprocess, sys, tempfile

# 콘솔이 cp949여도 찍지 못하는 글자 때문에 멈추지 않게 한다
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass

TYPES = ("cards", "table", "open", "list", "index")
TEXT_KEYS = ("q", "a", "why", "title", "text", "term", "full", "desc", "source")
CODE_WIDTH = 46   # 390px 화면에서 가로로 밀지 않고 보이는 글자 수(대략)


def main():
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(2)
    h = open(sys.argv[1], encoding="utf-8").read()
    m = re.search(r'<script id="deck" type="application/json">(.*?)</script>', h, re.S)
    if not m:
        sys.exit("deck 블록 없음")
    try:
        d = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        sys.exit(f"deck 블록 JSON 파싱 실패: {e}. 항목에 </script>가 그대로 들어 있으면 블록이 중간에 끊긴다(build.py로 다시 빌드할 것)")
    errs, warns = [], []
    # build.py는 <를 <로 바꿔 넣는다. 그대로 남은 <는 손으로 고친 흔적이고 <!--나 <script와 만나면 페이지가 하얗게 뜬다.
    if "<" in m.group(1): errs.append("덱 데이터에 이스케이프 안 된 <가 있음(\\u003c로 쓰거나 build.py로 다시 빌드할 것)")
    meta, units, tabs = d.get("meta") or {}, d.get("units") or [], d.get("tabs") or []

    if not meta.get("course"): errs.append("meta.course 없음")
    uids = [str(u.get("id")) for u in units]
    if len(set(uids)) != len(uids): errs.append("units: id 중복")
    for u in units:
        if not u.get("label"): errs.append(f"units {u.get('id')}: label 없음")
    if not 1 <= len(tabs) <= 5: errs.append(f"탭은 1~5개여야 함. 현재 {len(tabs)}개")
    tids = [t.get("id") for t in tabs]
    if len(set(tids)) != len(tids): errs.append("tabs: id 중복")

    used_units, summary = set(), []
    for t in tabs:
        tid, ty, items = t.get("id"), t.get("type"), t.get("items") or []
        if not re.match(r"^[a-z][a-z0-9]*$", str(tid or "")): errs.append(f"탭 id '{tid}': 소문자와 숫자만")
        if ty not in TYPES: errs.append(f"탭 {tid}: 알 수 없는 type {ty}"); continue
        if not t.get("label"): errs.append(f"탭 {tid}: label 없음")
        if len(str(t.get("label", ""))) > 5: warns.append(f"탭 {tid}: label이 5자를 넘으면 아래 메뉴에서 잘릴 수 있음")
        if not items and not (ty == "cards" and all(dk.get("from") for dk in t.get("decks") or [{}])):
            errs.append(f"탭 {tid}: 항목이 없음")
        need = {"cards": ("q", "a"), "table": ("title", "head", "rows"), "open": ("title",),
                "list": ("text",), "index": ("term",)}[ty]
        for n, it in enumerate(items):
            tag = f"{tid}[{n}]"
            if not isinstance(it, dict): errs.append(f"{tag}: 항목은 객체여야 함"); continue
            for k in need:
                if it.get(k) in (None, "", []): errs.append(f"{tag}: {k} 없음")
            if not it.get("source"): errs.append(f"{tag}: source 없음 (근거 없는 항목 금지)")
            if units:
                if str(it.get("unit")) not in uids: errs.append(f"{tag}: unit '{it.get('unit')}'이 units에 없음")
                else: used_units.add(str(it.get("unit")))
            for k in TEXT_KEYS:
                v = it.get(k)
                if isinstance(v, str) and re.search(r"\*\*|\[\[|<br|^#{1,4} |\$[^$\n]+\$", v, re.M):
                    errs.append(f"{tag}.{k}: 마크다운이나 HTML 흔적 ({v[:40]})")
            if isinstance(it.get("code"), str):
                w = max(len(l) for l in it["code"].split("\n"))
                if w > CODE_WIDTH: warns.append(f"{tag}: 코드 폭 {w}자 (가로로 밀어야 보임)")
            if ty == "table":
                head, rows = it.get("head") or [], it.get("rows") or []
                if len(head) < 2: errs.append(f"{tag}: head는 2칸 이상")
                if any(not isinstance(r, list) or len(r) != len(head) for r in rows): errs.append(f"{tag}: 행의 칸 수가 head와 다름")
                if len(head) > 5: warns.append(f"{tag}: 열 {len(head)}개. 휴대폰에서는 4개 이하가 읽기 좋음")
            if ty == "open" and not any(it.get(k) for k in ("text", "steps", "code", "notes")):
                errs.append(f"{tag}: 펼쳤을 때 보일 내용(text, steps, code, notes)이 없음")
            if ty == "index" and not (it.get("full") or it.get("desc")): errs.append(f"{tag}: full이나 desc 중 하나는 필요")
        if ty == "cards":
            decks = t.get("decks") or [{"id": "all", "label": t.get("label")}]
            dids = [dk.get("id") for dk in decks]
            if len(set(dids)) != len(dids): errs.append(f"탭 {tid}: decks id 중복")
            if len(decks) > 4: errs.append(f"탭 {tid}: 묶음(decks)은 4개 이하")
            other_index = {x.get("id"): x for x in tabs if x.get("type") == "index"}
            for dk in decks:
                did, frm = dk.get("id"), dk.get("from")
                if not dk.get("label"): errs.append(f"탭 {tid} 묶음 {did}: label 없음")
                if frm and frm not in dids and frm not in other_index:
                    errs.append(f"탭 {tid} 묶음 {did}: from '{frm}'은 같은 탭의 묶음 id나 index 탭 id여야 함"); continue
                if frm in other_index:
                    src_items = [x for x in other_index[frm].get("items") or [] if isinstance(x, dict)]
                    if dk.get("reverse"):   # 뜻을 보고 용어를 답한다
                        mine = [{"q": x.get("desc") or x.get("full"), "a": x.get("term")} for x in src_items]
                        leak = [x for x in src_items if str(x.get("term", "")).lower() in str(x.get("desc") or x.get("full") or "").lower()]
                        if leak: warns.append(f"탭 {tid} 묶음 {did}: 뜻(desc, 없으면 full)에 용어가 그대로 들어 있어 답이 드러나는 항목 {len(leak)}개: " + ", ".join(str(x.get("term")) for x in leak[:8]))
                    else:
                        mine = [{"q": x.get("term"), "a": x.get("full") or x.get("desc")} for x in src_items]
                else:
                    src = frm or did
                    mine = [x for x in items if isinstance(x, dict) and x.get("deck", dids[0]) == src]
                if not mine: errs.append(f"탭 {tid} 묶음 {did}: 카드가 없음"); continue
                seen = set()
                for x in mine:
                    key = (x.get("q"), x.get("code"))
                    if key in seen: errs.append(f"탭 {tid} 묶음 {did}: 질문 중복 ({str(x.get('q'))[:30]})")
                    seen.add(key)
                if dk.get("mc"):
                    if len({str(x.get("a")) for x in mine if not x.get("code")}) < 4:
                        errs.append(f"탭 {tid} 묶음 {did}: 4지선다는 서로 다른 답이 4개 이상 필요")
                    long = [x for x in mine if len(str(x.get("a"))) > 30]
                    if long:
                        where = f" (묶음 {frm}의 카드를 고칠 것)" if frm else ""
                        names = ", ".join(str(x.get("q"))[:18] for x in long[:5])
                        warns.append(f"탭 {tid} 묶음 {did}: 답이 30자를 넘는 카드 {len(long)}장{where}. 4지선다 보기로는 김: {names}")
                summary.append(f"{t.get('label')}/{dk.get('label')} {len(mine)}")
            yn = [x for x in items if isinstance(x, dict) and re.match(r"^(예|네|아니요|아니오|O|X|참|거짓)([\s,.(]|$)", str(x.get("a", "")))]
            if yn: warns.append(f"탭 {tid}: 예, 아니요로 답하는 카드 {len(yn)}장. 답을 떠올리는 질문으로 바꿀 것: " + ", ".join(str(x.get("q"))[:18] for x in yn[:5]))
            if items and not any(isinstance(x, dict) and x.get("star") for x in items):
                warns.append(f"탭 {tid}: star가 하나도 없음. 자료에 교수 강조 기록이 있었다면 그 카드에 star를 줄 것")
            for x in items:
                if isinstance(x, dict) and "deck" in x and x["deck"] not in dids: errs.append(f"탭 {tid}: 카드의 deck '{x['deck']}'이 decks에 없음")
        else:
            summary.append(f"{t.get('label')} {len(items)}")

    for u in units:
        if str(u.get("id")) not in used_units: warns.append(f"단원 {u.get('label')}: 항목이 하나도 없음")
    per = {u: 0 for u in uids}
    for t in tabs:
        for it in t.get("items") or []:
            if isinstance(it, dict) and str(it.get("unit")) in per: per[str(it.get("unit"))] += 1
    if len(per) > 1 and min(per.values()) and max(per.values()) > 5 * min(per.values()):
        warns.append(f"단원별 분량 차이가 큼: {per}")

    body = re.sub(r"base64,[A-Za-z0-9+/=]+", "", h)
    banned = sorted(set(re.findall("[" + "".join(chr(c) for c in (0x2014, 0x2015, 0xB7, 0x318D, 0x30FB)) + "]", body)))
    if banned: errs.append("금지 문자 사용: " + " ".join(repr(c) for c in banned) + " (em dash, 가운뎃점). 쉼표, 슬래시, 괄호로 바꿀 것")
    urls = re.findall(r'(?:src|href)\s*=\s*["\']?https?://[^\s"\'>]+', h)
    if urls: errs.append(f"외부 자원 참조가 있음(오프라인에서 깨짐): {urls[:3]}")
    if shutil.which("node"):
        js = re.findall(r"<script>(.*?)</script>", h, re.S)[-1]
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js); path = f.name
        r = subprocess.run(["node", "--check", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode: errs.append("JS 문법 오류: " + r.stderr.strip()[:200])

    print(f"{meta.get('course')} {meta.get('exam', '')} | 단원 {len(units)} | " + " | ".join(summary))
    print(f"크기 {len(h.encode()):,} bytes | 단원별 항목 수 {per}")
    if warns:
        print("WARNINGS:"); [print(" -", w) for w in warns[:40]]
        if len(warns) > 40: print(f" - 그 밖에 {len(warns) - 40}건")
    if errs:
        print("ERRORS:"); [print(" -", e) for e in errs[:60]]
        if len(errs) > 60: print(f" - 그 밖에 {len(errs) - 60}건")
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
