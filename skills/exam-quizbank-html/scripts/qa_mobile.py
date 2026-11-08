#!/usr/bin/env python3
"""모바일 레이아웃 QA (선택). 사용: python3 scripts/qa_mobile.py 출력파일.html
6개 기기 프로필(320~844px, 가로, 태블릿)에서 홈/학습/시험/결과/다크 화면을 돌며
가로 스크롤, 글자 잘림, 리본 겹침, 44px 미만 탭 타깃, 12px 미만 글자를 검사한다.
문항이 6개 이상이고 1~6번이 mc, blank, short, ox, mc, mc 순이 아니어도 동작하지만, 그 순서일 때 가장 많은 화면을 본다.
QA_SHOTS=폴더 환경변수를 주면 스크린샷을 저장한다. playwright 없으면 종료 코드 3.
"""
import asyncio, json
try:
    from playwright.async_api import async_playwright
except ImportError:
    import sys; print("playwright 없음 → 건너뜀"); sys.exit(3)
DEV = {
 'iPhone SE 375x667': dict(viewport={'width':375,'height':667},device_scale_factor=2,is_mobile=True,has_touch=True),
 'iPhone 14 Pro 393x852': dict(viewport={'width':393,'height':852},device_scale_factor=3,is_mobile=True,has_touch=True),
 'Galaxy S20 360x800': dict(viewport={'width':360,'height':800},device_scale_factor=3,is_mobile=True,has_touch=True),
 'Small 320x568': dict(viewport={'width':320,'height':568},device_scale_factor=2,is_mobile=True,has_touch=True),
 'Landscape 844x390': dict(viewport={'width':844,'height':390},device_scale_factor=2,is_mobile=True,has_touch=True),
 'iPad 768x1024': dict(viewport={'width':768,'height':1024},device_scale_factor=2,is_mobile=True,has_touch=True),
}
CHECK_JS = """(() => {
  const de=document.documentElement; const out={hscroll: de.scrollWidth>de.clientWidth+1, issues:[]};
  const vw=de.clientWidth;
  for (const el of document.querySelectorAll('body *')) {
    const r=el.getBoundingClientRect(); if(r.width===0||r.height===0) continue;
    if (r.right>vw+1 && getComputedStyle(el).position!=='absolute') out.issues.push('overflow-right '+el.tagName+'.'+(el.className||'').toString().split(' ')[0]+' '+Math.round(r.right-vw)+'px');
    // text clipped horizontally (ellipsis not intended)
    if (el.children.length===0 && el.scrollWidth>el.clientWidth+2 && getComputedStyle(el).overflow!=='auto' && getComputedStyle(el).textOverflow!=='ellipsis' && !el.closest('pre')) out.issues.push('text-clip '+el.tagName+'.'+(el.className||'').toString().split(' ')[0]+' "'+(el.textContent||'').trim().slice(0,20)+'"');
  }
  // overlap: ribbon vs star / badges
  const rb=document.querySelector('.ribbon span'); const star=document.querySelector('.card-tools .icon-btn'); const meta=document.querySelector('.card-tools .meta');
  if(rb&&meta){const a=rb.getBoundingClientRect(),b=meta.getBoundingClientRect(); if(a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top) out.issues.push('ribbon overlaps meta');}
  // small tap targets
  for (const b of document.querySelectorAll('button')) { const r=b.getBoundingClientRect(); if(r.width&&r.height&&r.height<44&&r.width<44) out.issues.push('tap<44 '+(b.textContent.trim().slice(0,10)||b.getAttribute('aria-label'))); }
  // body font size min
  let minfs=99; for (const el of document.querySelectorAll('body *')) { if(el.children.length===0&&el.textContent.trim()){const fs=parseFloat(getComputedStyle(el).fontSize); if(fs<minfs) minfs=fs;} } out.minFont=minfs;
  return out;
})()"""
import os, sys
async def main():
    if len(sys.argv)!=2: print(__doc__); sys.exit(2)
    url='file://'+os.path.abspath(sys.argv[1])
    async with async_playwright() as p:
        import shutil
        exe=shutil.which('google-chrome') or shutil.which('chromium')
        b=await p.chromium.launch(executable_path=exe,args=['--no-sandbox']) if exe else await p.chromium.launch()
        total=0; bad=[]
        for name,opts in DEV.items():
            ctx=await b.new_context(**opts); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e: errs.append(str(e)))
            await pg.goto(url); await pg.evaluate("localStorage.clear()"); await pg.reload()
            await pg.wait_for_timeout(150)
            slug=name.split()[0].lower()+name.split()[-1]
            async def chk(tag, shot=None):
                nonlocal total
                r=await pg.evaluate(CHECK_JS); total+=1
                if shot and os.environ.get('QA_SHOTS'): await pg.screenshot(path=os.path.join(os.environ['QA_SHOTS'], f'{slug}-{shot}.png'), full_page=True)
                if r['hscroll'] or r['issues'] or r['minFont']<12:
                    bad.append((name,tag,r))
            await chk('home','home')
            await pg.click('#opt-shuffle'); await pg.click('#opt-shuffle-choices'); await pg.click('.mode[data-mode=study]')
            n=await pg.evaluate("JSON.parse(document.getElementById('bank').textContent).questions.length")
            for i in range(min(n,6)):
                await pg.wait_for_timeout(120)
                await chk(f'q{i+1} before', f'q{i+1}' if i<2 else None)
                if await pg.evaluate("!!document.querySelector('#short-in')"):
                    await pg.fill('#short-in', 'x' if i%2 else 'y'); await pg.keyboard.press('Enter')
                else:
                    cnt=await pg.locator('.choice').count(); await pg.tap(f'.choice >> nth={min(i%3, cnt-1)}')
                await pg.wait_for_timeout(400); await chk(f'q{i+1} graded', f'q{i+1}-graded' if i<2 else None)
                await pg.keyboard.press('Space')
            if n>6: await pg.click('#btn-home')
            else: await chk('result','result'); await pg.click('#r-home')
            await pg.click('.mode[data-mode=exam]')
            await chk('exam q1')
            for _ in range(n-1): await pg.click('button.btn:text-is("다음")')
            await pg.click('text=제출하고 채점'); await pg.wait_for_timeout(200); await chk('exam missing notice','exam-missing')
            # dark
            await pg.click('#btn-home'); await pg.click('#btn-theme'); await pg.click('.mode[data-mode=study]'); await pg.tap('.choice >> nth=1'); await pg.wait_for_timeout(400); await chk('dark graded','dark')
            if errs: bad.append((name,'JS errors',errs))
            await ctx.close()
        await b.close()
        print(f'checked {total} screens across {len(DEV)} devices')
        for n,t,r in bad: print('ISSUE',n,'|',t,'|',json.dumps(r,ensure_ascii=False)[:400])
        if not bad: print('NO LAYOUT ISSUES')
        sys.exit(1 if bad else 0)
asyncio.run(main())
