"""4번 인물 맞추기(눈코입 조각) 확인: 폰으로 이름 제출, 오답 누적, 띄어쓰기 무시, 괄호 안 별명도 정답, 맞히면 원본 공개."""
import asyncio, os, tempfile
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw
BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}
NAMES = ['침착맨(이말년, 이병건)', '브루노 마스', '페이커(이상혁)', '카리나', '톰 홀랜드']


def fake_dir():
    root = os.path.join(tempfile.mkdtemp(), '사진_게임용')
    for sub, col in (('조각', (200, 120, 120)), ('원본', (120, 200, 120))):
        d = os.path.join(root, '인물 맞추기 게임', sub); os.makedirs(d)
        for n in NAMES:
            im = Image.new('RGB', (600, 400), col); ImageDraw.Draw(im).text((20, 180), sub, fill='black'); im.save(os.path.join(d, n + '.jpg'))
    d = os.path.join(root, '하혁'); os.makedirs(d)
    for i in range(3): Image.new('RGB', (100, 100), (i * 40, 0, 0)).save(os.path.join(d, f'0{i}.jpg'))
    return root


async def main():
    pdir = os.environ.get('PHOTO_DIR') or fake_dir()
    async with async_playwright() as p:
        b = await p.chromium.launch(**CHR, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(); errs = []

        async def page(url, w, h):
            pg = await ctx.new_page(); await pg.set_viewport_size({'width': w, 'height': h})
            pg.on('pageerror', lambda e: errs.append(url + ' ' + str(e)))
            pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
            await pg.goto(url); return pg

        d = await page(BASE + '?mode=display&key=party1212&mock', 1280, 760)
        await d.evaluate("localStorage.clear();indexedDB.deleteDatabase('party_photos')"); await d.reload(); await d.wait_for_timeout(600)
        await d.set_input_files('[data-pin]', pdir); await d.wait_for_timeout(1200)
        await d.click('[data-start]')
        st = lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        print('lp', (await st()).get('lp'))
        h = await page(BASE + '?mode=host&key=party1212&mock', 390, 844)
        ps = []
        for i, n in enumerate(['민수', '지영']):
            pg = await page(BASE + f'?mock&slot={i}', 390, 844); await pg.wait_for_timeout(300)
            await pg.fill('#nm', n); await pg.click('[data-c=join]'); ps.append(pg)
        await d.wait_for_timeout(500)
        await h.evaluate("document.querySelector('[data-c=go][data-v=face]').click()"); await h.wait_for_timeout(600)
        await d.screenshot(path='fq_rules.png')
        await h.click('.stage [data-c=rulesEnd]'); await h.wait_for_timeout(500)

        async def say(pi, text, enter=False):
            await ps[pi].fill('#fans', text)
            if enter: await ps[pi].press('#fans', 'Enter')
            else: await ps[pi].click('[data-c=fsub]')
            await ps[pi].wait_for_timeout(1300)

        s = await st(); fp = s['fp']; print('연습 문제', fp['n'], fp.get('al'))
        await say(1, '유재석'); await say(0, '강호동', enter=True)
        s = await st(); assert [x['t'] for x in s['fw']] == ['유재석', '강호동'], s['fw']
        assert not s['rev']
        await d.screenshot(path='fq_prac_wrong.png')
        await say(1, '유재석')   # 같은 오답은 한 번만
        s = await st(); assert len(s['fw']) == 2
        ans = (fp.get('al') or [fp['n']])[-1]
        await say(0, ans.replace(' ', ''))
        s = await st(); assert s['rev'] and s['fwin'], s
        assert not s.get('cnt'), '연습은 개수 없음'
        await d.screenshot(path='fq_prac_right.png'); await ps[1].screenshot(path='fq_p_right.png')
        src = await d.get_attribute('.fqi img', 'src'); assert src.startswith('blob:'), src

        await h.click('.stage [data-c=pracEnd]'); await h.wait_for_timeout(500)
        s = await st(); n = len(s['fq']); print('본게임 문제 수', n)
        assert n == len(NAMES) - 1 if not os.environ.get('PHOTO_DIR') else n > 0
        got = {}
        for qi in range(n):
            s = await st(); it = s['fq'][qi]
            await say(1, '오답' + str(qi))
            al = it.get('al') or []
            text = al[0] if al else it['n']
            if ' ' in text: text = text.replace(' ', '')          # 띄어쓰기 빼고
            elif len(text) >= 2 and not al: text = text[0] + ' ' + text[1:]   # 띄어쓰기 넣고
            who = qi % 2
            await say(who, text)
            s = await st(); assert s['rev'] and s['fwin'], (qi, it, text, s.get('fw'))
            assert any(x['t'] == '오답' + str(qi) for x in s['fw'])
            got[who] = got.get(who, 0) + 1
            if qi == 0: await d.screenshot(path='fq_main_right.png'); await h.screenshot(path='fq_host.png')
            if qi < n - 1: await h.click('[data-c=q][data-v="1"]'); await h.wait_for_timeout(500)
        s = await st(); print('cnt', s['cnt'])
        assert sorted(s['cnt'].values()) == sorted(got.values()), (s['cnt'], got)
        # 아무도 못 맞힘 → 정답 공개
        await h.click('[data-c=q][data-v="-1"]'); await h.wait_for_timeout(400)
        await h.click('[data-c=reveal]'); await h.wait_for_timeout(400)
        s = await st(); assert s['rev'] and not s.get('fwin')
        print('errors', errs); assert not errs
        print('OK'); await b.close()

asyncio.run(main())
