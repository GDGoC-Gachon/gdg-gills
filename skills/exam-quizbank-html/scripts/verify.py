#!/usr/bin/env python3
"""빌드된 문제은행 HTML 정적 검증. 사용: python3 scripts/verify.py 출력파일.html
검사: JSON 파싱, 문제 데이터 안의 이스케이프 안 된 <, id 중복, answer 인덱스 범위, 보기 중복, blank 빈칸 유무, short 배열, ox bool,
      topic/explanation/source 누락, 문제 데이터 밖의 외부 URL 0개, 폰트 내장 여부, 스크립트 문법(node 있으면).
      concept 존재, explanation 길이, why_wrong 커버리지, 금지 문자(em dash, 가운뎃점),
      meta의 course/exam/date/scope 문자열 여부.
종료 코드 0 = 통과.
"""
import json, os, re, shutil, subprocess, sys, tempfile


def main():
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(2)
    h = open(sys.argv[1], encoding="utf-8").read()
    m = re.search(r'<script id="bank" type="application/json">(.*?)</script>', h, re.S)
    if not m:
        sys.exit("bank 블록 없음")
    try:
        b = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        sys.exit(f"bank 블록 JSON 파싱 실패: {e}. 문항에 </script>가 그대로 들어 있으면 블록이 중간에 끊긴다(build.py로 다시 빌드할 것)")
    qs = b.get("questions", [])
    errs, ids = [], set()
    # build.py는 <를 \u003c로 바꿔 넣는다. 그대로 남은 <는 손으로 고친 흔적이고 <!--나 <script와 만나면 블록이 끊길 수 있다.
    if "<" in m.group(1): errs.append("문제 데이터에 이스케이프 안 된 <가 있음(\\u003c로 쓰거나 build.py로 다시 빌드할 것)")
    meta = b.get("meta") or {}
    if not isinstance(meta, dict): errs.append("meta는 객체여야 함")
    else:
        for k in ("course", "exam", "date", "scope"):
            # 템플릿은 빈 값(null, 0, false)을 빈 문자열로 보내므로 그 밖의 값만 막는다.
            if meta.get(k) and not isinstance(meta[k], str):
                errs.append(f"meta.{k}: 문자열이어야 함(예: \"2026-10-20\"). 숫자 같은 값이면 풀이 자동 저장이 거부됨")
    for q in qs:
        qid = q.get("id", "?")
        if qid in ids: errs.append(f"{qid}: 중복 id")
        ids.add(qid)
        t = q.get("type")
        if t not in ("mc", "blank", "short", "ox"): errs.append(f"{qid}: 알 수 없는 type {t}")
        if t in ("mc", "blank"):
            ch = q.get("choices") or []
            if not (isinstance(q.get("answer"), int) and 0 <= q["answer"] < len(ch)): errs.append(f"{qid}: answer 인덱스 범위")
            if len(set(map(str, ch))) != len(ch): errs.append(f"{qid}: 보기 중복")
            if len(ch) < 3: errs.append(f"{qid}: 보기 3개 미만")
        if t == "blank" and not re.search(r"_{2,}", q.get("prompt", "")): errs.append(f"{qid}: 프롬프트에 빈칸(____) 없음")
        if t == "short" and not (isinstance(q.get("answer"), list) and q["answer"]): errs.append(f"{qid}: short answer는 비어있지 않은 배열")
        if t == "ox" and not isinstance(q.get("answer"), bool): errs.append(f"{qid}: ox answer는 true/false")
        for k in ("prompt", "topic", "explanation", "source"):
            if not q.get(k): errs.append(f"{qid}: {k} 없음")
        if not q.get("concept"): errs.append(f"{qid}: concept(핵심 개념) 없음")
        if len(str(q.get("explanation", ""))) < 80: errs.append(f"{qid}: explanation이 너무 짧음(80자 미만). 단계별로 풀어 쓸 것")
        if t in ("mc", "blank"):
            ww = q.get("why_wrong") or {}
            missing = [i for i in range(len(q.get("choices") or [])) if i != q.get("answer") and not ww.get(str(i))]
            if missing: errs.append(f"{qid}: why_wrong 누락 보기 {missing}")
        if t == "ox" and not (q.get("why_wrong") or {}).get("1" if q.get("answer") else "0"):
            errs.append(f"{qid}: ox는 why_wrong에 반대 답을 고른 사람을 위한 설명 필요 (키 '{'1' if q.get('answer') else '0'}')")
    types = {t: sum(q.get("type") == t for q in qs) for t in ("mc", "blank", "short", "ox")}
    topics = sorted({q.get("topic", "") for q in qs})
    # 문항과 출처에 글자로 적힌 주소는 화면에 텍스트로만 나오므로, 문제 데이터 밖(템플릿)의 URL만 센다.
    urls = re.findall(r'https?://[^\s"\')]+', h[:m.start(1)] + h[m.end(1):])
    banned = sorted(set(re.findall("[\u2014\u00b7]", re.sub(r"base64,[A-Za-z0-9+/=]+", "", h))))
    if banned: errs.append("금지 문자 사용: " + " ".join(repr(c) for c in banned) + " (em dash, 가운뎃점)")
    print(f"문항 {len(qs)} | 유형 {types} | 주제 {topics}")
    print(f"외부 URL {len(urls)}개 {urls[:3]} | 폰트 내장 {'data:font/woff' in h} | 크기 {len(h.encode()):,} bytes")
    if urls: errs.append("외부 URL이 있음(오프라인 깨짐)")
    if len(qs) < 5: errs.append("문항이 5개 미만")
    if shutil.which("node"):
        js = re.findall(r"<script>(.*?)</script>", h, re.S)[-1]
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js); path = f.name
        try:
            r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
        finally:
            os.unlink(path)
        if r.returncode: errs.append("JS 문법 오류: " + r.stderr.strip()[:200])
        else: print("JS 문법 OK")
    if errs:
        print("ERRORS:"); [print(" -", e) for e in errs]; sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
