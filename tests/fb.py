import asyncio,json
from playwright.async_api import async_playwright
import os
BASE=os.environ.get('BASE','http://localhost:8768/index.html')
CHR={'executable_path':os.environ['CHROME']} if os.environ.get('CHROME') else {}
NAMES=['민수','지영','철수','영희','수진','현우','다은','준호','서연','태민']
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(**CHR,args=['--no-sandbox'])
        ctx=await b.new_context(); errs=[]
        async def page(url,size=(390,844)):
            pg=await ctx.new_page(); await pg.set_viewport_size({'width':size[0],'height':size[1]})
            pg.on('pageerror',lambda e:errs.append(url[-20:]+' '+str(e))); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
            await pg.goto(url); return pg
        d=await page(BASE+'?mode=display&key=party1212&mock',(1280,720))
        await d.evaluate("localStorage.clear()"); await d.reload(); await d.wait_for_timeout(300); await d.click('.cover button')
        h=await page(BASE+'?mode=host&key=party1212&mock')
        ps=[]
        for i,n in enumerate(NAMES):
            pg=await page(BASE+f'?mock&slot={i}'); await pg.wait_for_timeout(150); await pg.fill('#nm',n); await pg.locator('#nm').press('Enter'); ps.append(pg)
        await d.wait_for_timeout(600)
        st=lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        async def hc(sel,w=350): await h.click(sel); await h.wait_for_timeout(w)
        await hc('.stage [data-c=go][data-v=intro]',400); await d.screenshot(path='fb_intro.png'); await hc('.stage [data-c=go][data-v=cho]',500); await d.screenshot(path='fb_rules.png'); await ps[0].screenshot(path='fb_p_rules.png'); await hc('.stage [data-c=rulesEnd]',400)
        await d.screenshot(path='fb_prac.png')
        await ps[0].click('[data-c=buzz]',force=True); await h.wait_for_timeout(400); await hc('[data-c=judge][data-v=ok]')
        s=await st(); print('prac', s['prac'], 'cnt during prac', s['cnt'])
        await hc('.stage [data-c=pracEnd]',500); s=await st(); print('after pracEnd prac',s['prac'],'cnt',s.get('cnt'),'i',s.get('i'))
        await d.screenshot(path='fb_q1.png')
        for v in 'cde': await hc(f'[data-c=hint][data-v={v}]',250)
        await d.screenshot(path='fb_q1_hints.png')
        # jump to long title (index 12: 해리 포터와 마법사의 돌)
        for _ in range(12): await hc('[data-c=q][data-v="1"]',120)
        await hc('[data-c=hint][data-v=c]'); await d.screenshot(path='fb_long.png')
        await ps[1].click('[data-c=buzz]',force=True); await h.wait_for_timeout(400); await hc('[data-c=judge][data-v=ok]')
        await hc('[data-c=q][data-v="1"]'); await ps[2].click('[data-c=buzz]',force=True); await h.wait_for_timeout(400); await hc('[data-c=judge][data-v=ok]')
        await hc('[data-c=q][data-v="1"]'); await ps[1].click('[data-c=buzz]',force=True); await h.wait_for_timeout(400); await hc('[data-c=judge][data-v=ok]')
        await hc('[data-c=end]',500); await d.screenshot(path='fb_board.png')
        await hc('[data-c=award]',500); await d.screenshot(path='fb_board_aw.png')
        # penalty 0.3 to 지영
        pl=json.loads(await d.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('mockdb_party')).players)")); ids={v['name']:k for k,v in pl.items()}
        await h.click('details#more summary'); await h.wait_for_timeout(300)
        await h.fill(f'#pen_{ids["지영"]}','0.3'); await h.click(f'details#more [data-c=pen][data-v="{ids["지영"]}"]'); await h.wait_for_timeout(500)
        await d.screenshot(path='fb_pen.png'); await h.screenshot(path='fb_h_pen.png',full_page=True); await ps[1].screenshot(path='fb_p_score.png')
        s=await st(); print('after pen',{pl[k]['name']:v for k,v in s['score'].items()})
        await h.fill(f'#pen_{ids["지영"]}','0.3'); await h.click(f'details#more [data-c=penundo][data-v="{ids["지영"]}"]'); await h.wait_for_timeout(500)
        await d.screenshot(path='fb_undo.png'); await h.screenshot(path='fb_h_undo.png',full_page=True)
        s=await st(); print('after undo',{pl[k]['name']:v for k,v in s['score'].items()})
        print('ERR',errs); await b.close()
asyncio.run(main())
