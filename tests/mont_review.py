"""몽타주 정답 풀이 화면 확인: 연습 → 자동 풀이, 본게임 → 사회자 버튼으로 풀이/순위 전환."""
import asyncio, os
from playwright.async_api import async_playwright
BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**CHR, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context()
        errs = []

        async def page(url, w, h):
            pg = await ctx.new_page(); await pg.set_viewport_size({'width': w, 'height': h})
            pg.on('pageerror', lambda e: errs.append(url + ' ' + str(e)))
            pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
            await pg.goto(url); return pg

        d = await page(BASE + '?mode=display&key=party1212&mock', 1280, 760)
        await d.evaluate("localStorage.clear()"); await d.reload(); await d.wait_for_timeout(400)
        await d.click('.cover button')
        h = await page(BASE + '?mode=host&key=party1212&mock', 390, 844)
        ps = []
        for i, n in enumerate(['민수', '지영', '철수']):
            pg = await page(BASE + f'?mock&slot={i}', 390, 844); await pg.wait_for_timeout(300)
            await pg.fill('#nm', n); await pg.click('[data-c=join]'); ps.append(pg)
        await d.wait_for_timeout(600)
        st = lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")

        async def hc(sel, wait=400):
            await h.click(sel); await h.wait_for_timeout(wait)

        async def play(tag):
            await hc('[data-c=mset][data-v=\'{"speed":2}\']')
            await hc('[data-c=mstart]'); await d.wait_for_timeout(3300)
            pressed_wrong = False
            for _ in range(80):
                s = await st(); m = s['mont']
                if m['ph'] != 'run': break
                if m.get('started'):
                    it = m['seq'][m['i']]
                    try:
                        if it.get('rep'):
                            await ps[0].click('[data-c=mbuzz]', timeout=500, force=True)
                            await ps[1].click('[data-c=mbuzz]', timeout=500, force=True)
                        elif m['i'] >= 1 and not pressed_wrong:
                            await ps[2].click('[data-c=mbuzz]', timeout=500, force=True); pressed_wrong = True
                    except Exception:
                        pass
                await d.wait_for_timeout(600)
            await d.wait_for_timeout(800)
            s = await st(); m = s['mont']
            reps = [i for i, x in enumerate(m['seq']) if x.get('rep')]
            print(tag, 'ph', m['ph'], 'rv', m.get('rv'), 'n', m.get('n'), 'reps', reps,
                  'of', [m['seq'][i].get('of') for i in reps], 'cnt', s['cnt'])
            return m

        await h.evaluate("document.querySelector('[data-c=go][data-v=mont]').click()"); await h.wait_for_timeout(600)
        await d.screenshot(path='mr_rules.png')
        await hc('.stage [data-c=rulesEnd]', 600)
        m = await play('prac')
        assert m['rv'], '연습 끝나면 풀이가 자동으로 떠야 함'
        assert await d.locator('.rvt').count() == len(m['seq'])
        assert await d.locator('.rvt.rep').count() == sum(1 for x in m['seq'] if x.get('rep'))
        await d.screenshot(path='mr_prac_review.png'); await h.screenshot(path='mr_prac_host.png')

        await hc('.stage [data-c=pracEnd]', 600)
        await hc('[data-c=mset][data-v=\'{"len":20}\']')
        m = await play('main')
        assert not m['rv'], '본게임은 순위가 먼저'
        await d.screenshot(path='mr_main_rank.png')
        await hc('[data-c=mset][data-v=\'{"rv":true}\']', 600)
        assert await d.locator('.rvt').count() == len(m['seq'])
        await d.screenshot(path='mr_main_review.png'); await h.screenshot(path='mr_main_host.png')
        await hc('[data-c=mset][data-v=\'{"rv":false}\']', 600)
        assert await d.locator('.rvt').count() == 0
        print('errors', errs)
        assert not errs
        print('OK')
        await b.close()

asyncio.run(main())
