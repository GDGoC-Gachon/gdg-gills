#!/usr/bin/env python3
"""bank.json + assets/template.html + assets/fonts/*.woff -> 단일 오프라인 HTML.

사용:  python3 scripts/build.py bank.json 출력파일.html [--no-font]
폰트는 스킬 폴더에 동봉된 서브셋(woff)을 base64로 심는다. 네트워크 불필요.
"""
import base64, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEMPLATE = os.path.join(ROOT, "assets", "template.html")
FONTS = [("Pretendard-Regular.subset.woff", "100 500"), ("Pretendard-Bold.subset.woff", "600 900")]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__); sys.exit(2)
    bank_path, out_path = args
    no_font = "--no-font" in sys.argv

    bank = open(bank_path, encoding="utf-8").read()
    json.loads(bank)  # 문법 오류면 여기서 멈춘다
    # JSON에서 <는 문자열 안에만 나온다. 이스케이프해 두면 </script>나 <!--가 문항에 있어도 블록이 끊기지 않는다.
    bank = bank.replace("<", "\\u003c")

    s = open(TEMPLATE, encoding="utf-8").read()
    s, n = re.subn(r'(<script id="bank" type="application/json">)(.*?)(</script>)',
                   lambda m: m.group(1) + "\n" + bank.strip() + "\n" + m.group(3), s, count=1, flags=re.S)
    if n != 1:
        sys.exit("템플릿에서 bank 블록을 찾지 못했습니다.")

    if "/*__FONT_FACE__*/" not in s:
        sys.exit("템플릿에 /*__FONT_FACE__*/ 자리가 없습니다.")
    if no_font:
        s = s.replace("/*__FONT_FACE__*/", "/* 폰트 미내장: 시스템 폰트 스택 사용 */")
    else:
        faces = []
        for fname, rng in FONTS:
            p = os.path.join(ROOT, "assets", "fonts", fname)
            b64 = base64.b64encode(open(p, "rb").read()).decode()
            faces.append('@font-face{font-family:"QB Sans";font-weight:%s;font-style:normal;font-display:swap;'
                         'src:url(data:font/woff;base64,%s) format("woff")}' % (rng, b64))
        s = s.replace("/*__FONT_FACE__*/", "/* Pretendard 1.3.9 (SIL OFL 1.1) subset */\n" + "\n".join(faces))

    open(out_path, "w", encoding="utf-8").write(s)
    print(f"wrote {out_path} ({os.path.getsize(out_path):,} bytes, font={'no' if no_font else 'embedded'})")


if __name__ == "__main__":
    main()
