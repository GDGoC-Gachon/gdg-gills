#!/usr/bin/env python3
"""빌드된 HTML을 휴대폰 크기(390x844)로 캡처한다. 눈으로 확인하기 위한 선택 단계.

사용:  python3 scripts/shot.py 출력파일.html 캡처폴더 [--dark]

탭마다 한 장(카드 탭은 첫 묶음의 같은 카드로 문제와 정답 두 장)을 PNG로 저장하고 경로를 출력한다.
각 탭의 첫 화면만 찍는다. 4지선다 묶음, 아래쪽 표, 긴 답 카드는 찍히지 않으므로 직접 열어 확인한다.
그림 폭 500px 중 왼쪽 390px이 휴대폰 화면이고 오른쪽 회색은 여백이다.
Chrome이나 Edge가 필요하다. 없으면 종료 코드 3으로 끝나며 건너뛴 것이다.
"""
import json, os, re, shutil, subprocess, sys

# 콘솔이 cp949여도 찍지 못하는 글자 때문에 멈추지 않게 한다
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def browser():
    for p in CANDIDATES:
        if os.path.exists(p): return p
    for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome"):
        if shutil.which(n): return shutil.which(n)
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__); sys.exit(2)
    src_path, out_dir = args
    dark = "--dark" in sys.argv
    exe = browser()
    if not exe:
        print("Chrome이나 Edge를 찾지 못해 캡처를 건너뜀"); sys.exit(3)
    os.makedirs(out_dir, exist_ok=True)
    html = open(src_path, encoding="utf-8").read()
    deck = json.loads(re.search(r'<script id="deck" type="application/json">(.*?)</script>', html, re.S).group(1))
    # 등장 애니메이션 도중에 찍히면 흐리게 나오므로 끈다
    html = html.replace("</style>", "*{animation:none!important;transition:none!important}</style>", 1)
    # 카드 순서를 고정해 문제 화면과 정답 화면이 같은 카드가 되게 한다
    html = html.replace("<head>", "<head><script>Math.random=function(){return 0.5}</script>", 1)
    shots = []
    for t in deck["tabs"]:
        go = "document.querySelector('nav [data-t=%s]').click();" % t["id"]
        if t["type"] == "cards":
            shots.append((t["id"] + "_q", go))
            shots.append((t["id"] + "_a", go + "var c=document.querySelector('#t-%s .card');if(c)c.click();" % t["id"]))
        elif t["type"] == "open":
            shots.append((t["id"], go + "var d=document.querySelector('#t-%s details');if(d)d.open=true;" % t["id"]))
        else:
            shots.append((t["id"], go))
    # 시스템 임시 폴더는 샌드박스에서 쓰기가 막히는 일이 있어 캡처 폴더 안에 둔다
    tmp = os.path.abspath(os.path.join(out_dir, "_tmp"))
    os.makedirs(tmp, exist_ok=True)
    made = 0
    for name, js in shots:
        page = os.path.join(tmp, name + ".html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(html.replace("</body>", "<script>" + js + "</script></body>"))
        # 데스크톱 브라우저는 창 폭을 500px 아래로 줄이지 못하므로 390px 틀 안에 넣어 찍는다(오른쪽 회색은 여백)
        wrap = os.path.join(tmp, name + "_wrap.html")
        with open(wrap, "w", encoding="utf-8") as f:
            f.write('<!DOCTYPE html><meta charset="utf-8"><body style="margin:0;background:#777">'
                    '<iframe src="%s.html" style="display:block;width:390px;height:844px;border:0"></iframe>' % name)
        png = os.path.abspath(os.path.join(out_dir, name + ("_dark" if dark else "") + ".png"))
        cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
               "--window-size=500,844", "--screenshot=" + png]
        if dark: cmd.append("--blink-settings=preferredColorScheme=0")
        subprocess.run(cmd + ["file:///" + wrap.replace("\\", "/")], capture_output=True, timeout=90)
        if os.path.exists(png):
            made += 1; print(png)
        else:
            print("실패: " + name)
    shutil.rmtree(tmp, ignore_errors=True)
    if not made:
        print("캡처가 한 장도 나오지 않아 건너뜀"); sys.exit(3)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # 샌드박스가 파일 쓰기나 브라우저 실행을 막은 경우 등
        print("캡처를 건너뜀 (%s: %s). 다른 방법으로 다시 시도하지 말고 건너뛴 사실만 알릴 것" % (type(e).__name__, e))
        sys.exit(3)
