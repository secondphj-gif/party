"""참가자 10명 + 사회자 1명(보너스 합류) 큰 화면 1280×760 / 1920×1080 레이아웃 점검."""
import asyncio, json, os
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}
NAMES = [
    '김민수', '이지영', '박철수', '하혁이최고', '최영희',
    '정수진', '동언이짱짱', '강현우', '조다은', '창욱이멋짐',
]
HOST_PLAYER = '멋진혁준이'
SIZES = [(1280, 760), (1920, 1080)]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(
            **CHR,
            args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'],
        )
        ctx = await b.new_context()
        errs = []

        async def page(url, w=390, h=844):
            pg = await ctx.new_page()
            await pg.set_viewport_size({'width': w, 'height': h})
            pg.on('pageerror', lambda e: errs.append(url[-24:] + ' ' + str(e)))
            pg.on('dialog', lambda dlg: asyncio.ensure_future(dlg.accept()))
            await pg.goto(url)
            return pg

        d = await page(BASE + '?mode=display&key=party1212&mock', 1280, 760)
        await d.evaluate("localStorage.clear()")
        await d.reload()
        await d.wait_for_timeout(400)
        await d.click('.cover button')

        h = await page(BASE + '?mode=host&key=party1212&mock', 390, 844)
        ps = []
        for i, n in enumerate(NAMES):
            pg = await page(BASE + f'?mock&slot={i}')
            await pg.wait_for_timeout(150)
            await pg.fill('#nm', n)
            await pg.locator('#nm').press('Enter')
            ps.append(pg)
        await d.wait_for_timeout(600)

        st = lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")

        async def hc(sel, wait=400):
            await h.click(sel)
            await h.wait_for_timeout(wait)

        async def snap(name, extra_js=None):
            for w, vh in SIZES:
                await d.set_viewport_size({'width': w, 'height': vh})
                await d.wait_for_timeout(200)
                metrics = await d.evaluate("""() => {
                    const doc = document.documentElement;
                    const stage = document.querySelector('.stage');
                    const sr = stage ? stage.getBoundingClientRect() : null;
                    const sideOver = [...document.querySelectorAll('.side .pc')].filter(el => el.getBoundingClientRect().bottom > innerHeight + 1).length;
                    const sideClip = [...document.querySelectorAll('.side .pc .pn, .side .pc .ps')].filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.textContent.trim());
                    return {
                        W: innerWidth, H: innerHeight,
                        sw: doc.scrollWidth, sh: doc.scrollHeight,
                        xOver: doc.scrollWidth > innerWidth + 1,
                        yOver: doc.scrollHeight > innerHeight + 1,
                        stageBottom: sr ? Math.round(sr.bottom) : null,
                        sideOver, sideClip,
                    };
                }""")
                extra = await d.evaluate(extra_js) if extra_js else None
                fname = f'ten_{w}x{vh}_{name}.png'
                await d.screenshot(path=fname)
                print(f'SNAP {fname}', json.dumps({'m': metrics, 'x': extra}, ensure_ascii=False))
            await d.set_viewport_size({'width': 1280, 'height': 760})

        # 1. 로비 (10명)
        await snap('lobby', """() => {
            const ts = [...document.querySelectorAll('.tile')];
            const vis = ts.filter(t => t.getBoundingClientRect().bottom <= innerHeight + 1).length;
            return {tiles: ts.length, visible: vis};
        }""")

        # 2. 공통 설명
        await hc('.stage [data-c=go][data-v=intro]', 450)
        await snap('intro')

        # 3. 초성 퀴즈 → 상위 3명(5글자 이름 포함) 점수 획득 → 점수판 확정 (2열 배치)
        await hc('.stage [data-c=go][data-v=cho]', 450)
        await hc('.stage [data-c=rulesEnd]', 400)
        await hc('.stage [data-c=pracEnd]', 450)
        # 하혁이최고(3) 3개, 김민수(0) 2개, 동언이짱짱(6) 1개
        for idx in (3, 3, 3, 0, 0, 6):
            await ps[idx].click('[data-c=buzz]', force=True)
            await h.wait_for_timeout(350)
            await hc('[data-c=judge][data-v=ok]', 300)
            await hc('[data-c=q][data-v="1"]', 200)
        await hc('[data-c=end]', 450)
        await hc('[data-c=award]', 450)
        await snap('board_aw', """() => {
            const rows = [...document.querySelectorAll('.stage .row')];
            return rows.slice(0, 4).map(r => {
                const kids = [...r.children].map(c => ({
                    txt: c.textContent.trim(),
                    top: Math.round(c.getBoundingClientRect().top),
                    bot: Math.round(c.getBoundingClientRect().bottom),
                    clip: c.scrollWidth > c.clientWidth + 1,
                }));
                const wrapped = Math.max(...kids.map(k => k.top)) >= Math.min(...kids.map(k => k.bot));
                return {h: Math.round(r.getBoundingClientRect().height), wrapped, kids};
            });
        }""")

        # 4. 몽타주 30장 진행 + 정답 풀이
        await h.evaluate("document.querySelector('[data-c=go][data-v=mont]').click()")
        await h.wait_for_timeout(500)
        await hc('.stage [data-c=rulesEnd]', 400)
        await hc('.stage [data-c=pracEnd]', 450)
        await hc('[data-c=mset][data-v=\'{"len":30}\']', 300)
        await hc('[data-c=mset][data-v=\'{"speed":2}\']', 300)
        await hc('[data-c=mstart]', 3400)

        shot_run = False
        wrong_done = set()
        for _ in range(150):
            s = await st()
            m = s['mont']
            if m['ph'] != 'run':
                break
            if m.get('started'):
                if not shot_run:
                    await snap('mont_run', """() => {
                        const ring = document.querySelector('.ring');
                        const mf = document.querySelector('.mframe');
                        const rr = ring ? ring.getBoundingClientRect() : null;
                        const mr = mf ? mf.getBoundingClientRect() : null;
                        return {
                            ringBottom: rr ? Math.round(rr.bottom) : null,
                            gapToViewport: rr ? Math.round(innerHeight - rr.bottom) : null,
                            mframeH: mr ? Math.round(mr.height) : null,
                        };
                    }""")
                    shot_run = True
                it = m['seq'][m['i']]
                try:
                    if it.get('rep'):
                        await ps[3].click('[data-c=mbuzz]', timeout=400, force=True)
                        await ps[6].click('[data-c=mbuzz]', timeout=400, force=True)
                    elif m['i'] in (1, 5) and m['i'] not in wrong_done:
                        await ps[9].click('[data-c=mbuzz]', timeout=400, force=True)
                        wrong_done.add(m['i'])
                except Exception:
                    pass
            await d.wait_for_timeout(550)

        await d.wait_for_timeout(600)
        await hc('[data-c=mset][data-v=\'{"rv":true}\']', 600)
        await snap('mont_review30', """() => {
            const ts = [...document.querySelectorAll('.rvt')];
            const last = ts[ts.length - 1];
            const lr = last ? last.getBoundingClientRect() : null;
            const clipped = ts.filter(t => t.scrollHeight > t.clientHeight + 2).length;
            const badgeOverlap = ts.filter(t => {
                const no = t.querySelector('.no'), tg = t.querySelector('.tg');
                if (!no || !tg) return false;
                return no.getBoundingClientRect().right > tg.getBoundingClientRect().left - 1;
            }).length;
            return {
                count: ts.length,
                lastBottom: lr ? Math.round(lr.bottom) : null,
                gapToViewport: lr ? Math.round(innerHeight - lr.bottom) : null,
                clipped,
                badgeOverlap,
            };
        }""")
        await hc('[data-c=end]', 450)
        await hc('[data-c=award]', 450)

        # 5. 최종 순위 화면 (10명)
        await h.evaluate("document.querySelector('[data-c=go][data-v=final]').click()")
        await h.wait_for_timeout(500)
        await snap('final', """() => {
            const rows = [...document.querySelectorAll('.stage .row')];
            const last = rows[rows.length - 1];
            const lr = last ? last.getBoundingClientRect() : null;
            return {
                rows: rows.length,
                lastBottom: lr ? Math.round(lr.bottom) : null,
                gapToViewport: lr ? Math.round(innerHeight - lr.bottom) : null,
            };
        }""")

        # 6. 보너스 규칙 화면 (11번째 사회자 합류)
        await hc('.stage [data-c=go][data-v=drop]', 450)
        await hc('[data-c=dset][data-v=\'{"step":2000}\']', 300)
        await hc('[data-c=dset][data-v=\'{"intv":1.5}\']', 300)
        await hc('.stage [data-c=rules]', 500)
        p_host = await page(BASE + '?mock&slot=10')
        await p_host.wait_for_timeout(200)
        await p_host.fill('#nm', HOST_PLAYER)
        await p_host.locator('#nm').press('Enter')
        ps.append(p_host)
        await d.wait_for_timeout(500)
        await snap('drop_rules', """() => {
            const ts = [...document.querySelectorAll('.lobby.dr .tile')];
            const vis = ts.filter(t => t.getBoundingClientRect().bottom <= innerHeight + 1).length;
            const textOver = ts.filter(t => {
                const sp = t.querySelector('span');
                if (!sp) return false;
                const tr = t.getBoundingClientRect(), sr = sp.getBoundingClientRect();
                return sr.left < tr.left - 1 || sr.right > tr.right + 1;
            }).map(t => t.textContent.trim());
            const last = ts[ts.length - 1];
            const lr = last ? last.getBoundingClientRect() : null;
            return {
                tiles: ts.length,
                visible: vis,
                textOver,
                lastBottom: lr ? Math.round(lr.bottom) : null,
                gapToViewport: lr ? Math.round(innerHeight - lr.bottom) : null,
            };
        }""")

        # 7. 보너스 3판 진행 (10명 중 여러 명이 누름: 1판 4명, 2판 3명, 3판 3명) → 최종 공개
        await hc('[data-c=dready]', 400)
        await hc('.stage [data-c=pracEnd]', 400)

        async def play_drop(presses):
            await hc('[data-c=dgo]', 3300)
            for idx, delay in presses:
                await d.wait_for_timeout(delay)
                try:
                    await ps[idx].click('[data-c=press]', timeout=2500, force=True)
                except Exception as e:
                    print('press fail', idx, str(e)[:120])
            for _ in range(50):
                if (await st())['drop']['ph'] != 'count':
                    break
                await d.wait_for_timeout(500)
            await hc('[data-c=dnext]', 400)

        await play_drop([(0, 400), (1, 1600), (2, 1600), (3, 1600)])
        await play_drop([(4, 400), (5, 1600), (6, 1600)])
        await play_drop([(7, 400), (8, 1600), (9, 1600)])
        for _ in range(3):
            await hc('[data-c=drv]', 300)
        await snap('drop_final', """() => {
            const rows = [...document.querySelectorAll('.dfin .row')];
            const last = rows[rows.length - 1];
            const lr = last ? last.getBoundingClientRect() : null;
            const clipped = rows.filter(r => r.scrollWidth > r.clientWidth + 1).length;
            return {
                rows: rows.length,
                lastBottom: lr ? Math.round(lr.bottom) : null,
                gapToViewport: lr ? Math.round(innerHeight - lr.bottom) : null,
                clipped,
            };
        }""")

        print('ERR', errs)
        assert not errs, f'pageerrors: {errs}'
        print('OK')
        await b.close()


asyncio.run(main())
