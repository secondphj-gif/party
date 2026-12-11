import asyncio,json
from playwright.async_api import async_playwright
import os
BASE=os.environ.get('BASE','http://localhost:8768/index.html')
CHR={'executable_path':os.environ['CHROME']} if os.environ.get('CHROME') else {}
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(**CHR,args=['--no-sandbox'])
        ctx=await b.new_context();errs=[]
        async def page(url,w,h):
            pg=await ctx.new_page(); await pg.set_viewport_size({'width':w,'height':h}); pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('dialog',lambda d:asyncio.ensure_future(d.accept())); await pg.goto(url); return pg
        d=await page(BASE+'?mode=display&key=party1212&mock',1280,760)
        await d.evaluate("localStorage.clear()"); await d.reload(); await d.wait_for_timeout(400); await d.click('.cover button')
        h=await page(BASE+'?mode=host&key=party1212&mock',390,844)
        ps=[]
        for i,n in enumerate(['민수','지영']):
            pg=await page(BASE+f'?mock&slot={i}',390,844); await pg.wait_for_timeout(300); await pg.fill('#nm',n); await pg.click('[data-c=join]'); ps.append(pg)
        await d.wait_for_timeout(600)
        st=lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        await h.click('summary'); await h.wait_for_timeout(300)
        pid=list(json.loads(await d.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('mockdb_party')).players)")).keys())[0]
        inp=h.locator(f'#more #pen_{pid}')
        await inp.click(); await inp.type('0.3')
        # trigger state change elsewhere (player joins) to force re-render while typing
        pg=await page(BASE+'?mock&slot=5',390,844); await pg.wait_for_timeout(300); await pg.fill('#nm','철수'); await pg.click('[data-c=join]')
        await h.wait_for_timeout(800)
        print('value after rerender',await h.locator(f'#more #pen_{pid}').input_value())
        await h.locator(f'#more [data-c=pen][data-v="{pid}"]').click(); await h.wait_for_timeout(600)
        print('score',(await st())['score'])
        await h.locator(f'#more #pen_{pid}').fill('0.3'); await h.locator(f'#more [data-c=penundo][data-v="{pid}"]').click(); await h.wait_for_timeout(600)
        print('score after undo',(await st())['score'],errs)
        await b.close()
asyncio.run(main())
