#!/usr/bin/env python3
"""Playwright 동작 QA (선택). 사용: python3 scripts/qa.py 출력파일.html
학습 모드에서 첫 6문항을 유형에 맞게 풀고(일부는 일부러 틀림) 결과 화면까지 간 뒤,
시험 제출, 피드백 내보내기와 저장, 별표와 오답 모드 상태를 확인한다.
콘솔/페이지 에러, 대화상자 호출이 있으면 실패.
playwright와 chromium(또는 google-chrome)이 없으면 건너뛰고 종료 코드 3.
"""
import asyncio, json, os, shutil, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from serve_study import open_study_server

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("playwright 없음 → QA 건너뜀"); sys.exit(3)

NEXT = 'button.btn:text-is("다음")'


async def download_report(page, button):
    async with page.expect_download() as event:
        await page.click(button)
    download = await event.value
    report = json.loads((await download.path()).read_text(encoding="utf-8"))
    return download.suggested_filename, report


def archive_reports(report):
    importer = Path(__file__).with_name("study_history.py")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        legacy = {key: report[key] for key in ("kind", "meta")}
        legacy_result = {key: value for key, value in report["attempts"][0].items()
                         if key not in ("attempt_id", "completed_at")}
        legacy.update(version=1, last_result=legacy_result, feedback="")
        reports = {"previous.json": legacy, "latest.json": {
            **report, "attempts": [legacy_result, *report["attempts"]]
        }}
        for name, data in reports.items():
            (root / name).write_text(json.dumps(data), encoding="utf-8")
        subprocess.run([sys.executable, str(importer), folder, str(root / "previous.json"),
                        str(root / "latest.json"), str(root / "latest.json")], check=True,
                       capture_output=True, text=True)
        archive = root / ".study" / "exams"
        attempts = list(archive.glob("*/attempts/*.json"))
        notes = list(archive.glob("*/feedback/*.json"))
        return len(attempts) == len(report["attempts"]) + 1 and len(notes) == 1


async def check_auto_save(browser, path, ok):
    with TemporaryDirectory() as folder, open_study_server(Path(folder), Path(path), 0) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        page = await browser.new_page()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            await page.goto(url)
            count = await page.locator("#bank").evaluate("node => JSON.parse(node.textContent).questions.length")
            await page.click(".mode[data-mode=study]")
            for index in range(count):
                await page.get_by_text("모르겠어요, 넘기기", exact=True).click()
                if index < count - 1:
                    await page.get_by_text("다음 문제", exact=True).click()
            await page.locator("#study-status").filter(has_text=".study에 저장했어요.").wait_for(state="attached")
            attempts = Path(folder).glob(".study/exams/*/attempts/*.json")
            records = [json.loads(item.read_text(encoding="utf-8")) for item in attempts]
            ok("결과 보기나 다운로드 전 .study 자동 저장", len(records) == 1
               and records[0]["mode"] == "study" and records[0]["total"] == records[0]["skipped"])
            await page.get_by_text("결과 보기", exact=True).click()
            await page.reload()
            await page.locator("#study-status").filter(has_text=".study에 저장했어요.").wait_for(state="attached")
            ok("자동 저장 재시도에도 풀이 하나 유지", len(list(Path(folder).glob(".study/exams/*/attempts/*.json"))) == 1)
            for text in ("계산 문제를 늘려 줘.", "계산 문제를 늘리고 단위 변환도 넣어 줘."):
                await page.fill("#feedback-note", text)
                await page.locator("#feedback-note").blur()
                await page.locator("#feedback-status").filter(has_text="메모를 .study에 저장했어요.").wait_for()
            notes = [json.loads(item.read_text(encoding="utf-8"))
                     for item in Path(folder).glob(".study/exams/*/feedback/*.json")]
            ok("메모 자동 저장과 고친 판본의 작성 시각", len(notes) == 2
               and len({note["feedback_at"] for note in notes}) == 2
               and max(notes, key=lambda note: note["feedback_at"])["feedback"].endswith("넣어 줘."))
            await page.route("**/attempts", lambda route: route.abort())
            await page.click(".mode[data-mode=exam]")
            for _ in range(count - 1):
                await page.click(NEXT)
            await page.get_by_text("제출하고 채점", exact=True).click()
            await page.get_by_text("그래도 채점", exact=True).click()
            await page.locator("#study-status").filter(has_text="자동 저장에 실패했어요.").wait_for()
            await page.unroute("**/attempts")
            await page.reload()
            await page.locator("#study-status").filter(has_text=".study에 저장했어요.").wait_for(state="attached")
            records = [json.loads(item.read_text(encoding="utf-8"))
                       for item in Path(folder).glob(".study/exams/*/attempts/*.json")]
            ok("연결 실패 후 새로고침에서 시험 결과 재저장", sorted(record["mode"] for record in records) == ["exam", "study"])
            ok("새로고침 뒤 메모 재전송에도 두 건 유지", len(list(Path(folder).glob(".study/exams/*/feedback/*.json"))) == 2)
            if count >= 3:
                await page.click("#opt-shuffle")
                await page.click(".mode[data-mode=exam]")
                first = await page.locator(".choice").count()
                if first:
                    await page.keyboard.press("1")
                    await page.keyboard.press("ArrowRight")
                    await page.wait_for_timeout(400)
                    ok("시험: 선택 직후 직접 넘겨도 한 문항만 이동", "2 / " in await page.inner_text("#n-pos"))
            saved = {json.loads(item.read_text(encoding="utf-8"))["mode"]: item
                     for item in Path(folder).glob(".study/exams/*/attempts/*.json")}
            saved["study"].write_text('{"edited": true}\n', encoding="utf-8")
            saved["exam"].unlink()
            await page.reload()
            await page.locator("#study-status").filter(has_text="자동 저장에 실패했어요.").wait_for(state="attached")
            ok("거부된 풀이 뒤의 풀이도 저장", saved["exam"].exists())
            invalid = await page.request.post(url + "attempts", data={})
            ok("저장 요청에 로컬 세션 확인", invalid.status == 403)
        finally:
            await page.close()
            server.shutdown()
            worker.join()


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
            _, report = await download_report(pg, "#r-export")
            review = report["last_result"]["needs_review"]
            ok("메모 없이 학습 결과 내보내기", report["feedback"] == "" and report["last_result"]["mode"] == "study")
            ok("오답에 실제 제출한 답과 정답 포함", bool(review) and all(
                item["outcome"] == "incorrect" and isinstance(item["given"], str)
                and isinstance(item["expected"], str) and item["given"] != item["expected"] for item in review
            ))
            await pg.click("#r-home")
        ok("오답 모드 활성", not await pg.evaluate("document.querySelector('.mode[data-mode=wrong]').disabled"))
        await pg.click(".mode[data-mode=exam]")
        for i in range(n):
            if await pg.locator("#short-in").count():
                await pg.fill("#short-in", "   ")
            if i < n - 1:
                await pg.click(NEXT)
        await pg.click("text=제출하고 채점"); await pg.wait_for_timeout(200)
        ok("시험: 미응답 인라인 안내", "안 풀었어요" in await pg.inner_text("#actions"))
        await pg.click("text=그래도 채점"); await pg.wait_for_timeout(200)
        ok("시험: 결과 표시", await pg.evaluate("!document.querySelector('#view-result').classList.contains('hide')"))
        feedback_text = "다음에는 계산 문제를 늘려 줘."
        await pg.fill("#feedback-note", feedback_text)
        filename, report = await download_report(pg, "#r-export")
        ok("피드백 파일과 메모", filename == "quiz-feedback.json"
           and report["kind"] == "quizbank-feedback" and report["version"] == 2
           and report["feedback"] == feedback_text)
        summary = report["last_result"]
        ok("피드백에 최근 시험 결과 포함", summary["mode"] == "exam"
           and summary["total"] == summary["skipped"] == n
           and len(summary["needs_review"]) == n
           and all(item["outcome"] == "skipped" and item["given"] is None
                   for item in summary["needs_review"]))
        attempts = report["attempts"]
        ok("완료한 풀이마다 ID와 시각 부여", len(attempts) == (2 if n <= 6 else 1)
           and len({item["attempt_id"] for item in attempts}) == len(attempts)
           and all(item["completed_at"].endswith("Z") for item in attempts)
           and attempts[-1] == summary)
        ok("v1과 v2 이력을 .study에 중복 없이 보관", archive_reports(report))
        await pg.reload()
        ok("새로고침 후 피드백 유지", await pg.input_value("#feedback-note") == feedback_text)
        _, home_report = await download_report(pg, "#feedback-export")
        ok("홈에서 최근 결과 다시 내보내기", home_report == report)
        await pg.click("#opt-reset")
        await pg.click("#opt-reset")
        _, reset_report = await download_report(pg, "#feedback-export")
        ok("기록 초기화 후 메모 유지", reset_report["attempts"] == []
           and reset_report["last_result"] is None and reset_report["feedback"] == feedback_text)
        await check_auto_save(b, path, ok)
        await b.close()
    fails = [r for r in results if not r[1]]
    for name, c in results: print(("PASS " if c else "FAIL ") + name)
    print("errors:", errs)
    print(f"{len(results)-len(fails)}/{len(results)} passed")
    return 0 if not fails and not errs else 1


if __name__ == "__main__":
    if len(sys.argv) != 2: print(__doc__); sys.exit(2)
    sys.exit(asyncio.run(run(sys.argv[1])))
