#!/usr/bin/env python3
"""Playwright 동작 QA (선택). 사용: python3 scripts/qa.py 출력파일.html
학습 모드에서 첫 6문항을 유형에 맞게 풀고(일부는 일부러 틀림) 결과 화면까지 간 뒤,
시험 제출, 피드백 내보내기와 저장, 별표와 오답 모드 상태를 확인한다.
콘솔/페이지 에러, 대화상자 호출이 있으면 실패.
playwright와 chromium(또는 google-chrome)이 없으면 건너뛰고 종료 코드 3.
"""
import asyncio, json, os, shutil, sys

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("playwright 없음 → QA 건너뜀"); sys.exit(3)

NEXT = 'button.btn:text-is("다음")'


async def run(path):
    url = "file://" + os.path.abspath(path)
    errs, results = [], []
    def ok(name, cond): results.append((name, bool(cond)))
    async with async_playwright() as p:
        exe = shutil.which("google-chrome") or shutil.which("chromium") or None
        b = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 390, "height": 844})
        pg.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))
        pg.on("dialog", lambda d: errs.append("DIALOG " + d.message))
        pg.on("console", lambda m: errs.append("CONSOLE " + m.text) if m.type == "error" else None)
        await pg.goto(url); await pg.evaluate("localStorage.clear()"); await pg.reload()
        n = await pg.evaluate("JSON.parse(document.getElementById('bank').textContent).questions.length")
        ok("문항 로드", n > 0)
        ok("별표 모드 비활성(빈 상태)", await pg.evaluate("document.querySelector('.mode[data-mode=star]').disabled"))
        await pg.click("#opt-shuffle"); await pg.click("#opt-shuffle-choices")
        await pg.click(".mode[data-mode=study]")
        for i in range(min(n, 6)):
            await pg.wait_for_timeout(120)
            has_input = await pg.evaluate("!!document.querySelector('#short-in')")
            if has_input:
                await pg.fill("#short-in", "zz" if i % 2 else await pg.evaluate(
                    "(()=>{const q=JSON.parse(document.getElementById('bank').textContent).questions;const t=document.querySelector('.q').textContent;const m=q.find(x=>x.type==='short'&&t.startsWith(x.prompt.slice(0,20)));return m?String(m.answer[0]):'zz'})()"))
                await pg.keyboard.press("Enter")
            else:
                await pg.keyboard.press("1" if i % 2 == 0 else "2")
            await pg.wait_for_timeout(300)
            ok(f"문항 {i+1}: 채점 리본", await pg.evaluate("!!document.querySelector('.ribbon')"))
            await pg.keyboard.press("Space")
        if n > 6:
            await pg.click("#btn-home")
        else:
            ok("결과 화면", await pg.evaluate("!document.querySelector('#view-result').classList.contains('hide')"))
            await pg.click("#r-home")
        ok("오답 모드 활성", not await pg.evaluate("document.querySelector('.mode[data-mode=wrong]').disabled"))
        await pg.click(".mode[data-mode=exam]")
        await pg.click("text=제출하고 채점") if n == 1 else None
        for _ in range(min(n, 3) - 1):
            await pg.click(NEXT)
        if n > 3:
            for _ in range(n - 3):
                await pg.click(NEXT)
        await pg.click("text=제출하고 채점"); await pg.wait_for_timeout(200)
        ok("시험: 미응답 인라인 안내", "안 풀었어요" in await pg.inner_text("#actions"))
        await pg.click("text=그래도 채점"); await pg.wait_for_timeout(200)
        ok("시험: 결과 표시", await pg.evaluate("!document.querySelector('#view-result').classList.contains('hide')"))
        feedback_text = "다음에는 계산 문제를 늘려 줘."
        await pg.fill("#feedback-note", feedback_text)
        async with pg.expect_download() as event:
            await pg.click("#feedback-export")
        download = await event.value
        report = json.loads((await download.path()).read_text(encoding="utf-8"))
        ok("피드백 파일과 메모", download.suggested_filename == "quiz-feedback.json"
           and report["kind"] == "quizbank-feedback" and report["feedback"] == feedback_text)
        summary = report["last_result"]
        ok("피드백에 최근 시험 결과 포함", summary["mode"] == "exam"
           and summary["total"] == summary["skipped"] == n
           and len(summary["needs_review"]) == n
           and all(item["outcome"] == "skipped" for item in summary["needs_review"]))
        await pg.reload()
        ok("새로고침 후 피드백 유지", await pg.input_value("#feedback-note") == feedback_text)
        await b.close()
    fails = [r for r in results if not r[1]]
    for name, c in results: print(("PASS " if c else "FAIL ") + name)
    print("errors:", errs)
    print(f"{len(results)-len(fails)}/{len(results)} passed")
    return 0 if not fails and not errs else 1


if __name__ == "__main__":
    if len(sys.argv) != 2: print(__doc__); sys.exit(2)
    sys.exit(asyncio.run(run(sys.argv[1])))
