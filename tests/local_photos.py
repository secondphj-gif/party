"""큰 화면 '사진 폴더 불러오기' + 사진 몽타주 순서 규칙 확인.
PHOTO_DIR 환경변수가 없으면 같은 구조의 가짜 사진 폴더를 임시로 만든다.
확인: 새로고침 후에도 사진 유지, 사회자 화면 사진 수, 닮은꼴이 원본 첫 등장 바로 뒤, 포즈 둘 연속, 한 사람 최대 3번, 다시 나옴(rep)의 원본 번호.
"""
import asyncio, os, sys, json, tempfile
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw
BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}


def fake_dir():
    root = os.path.join(tempfile.mkdtemp(), '사진_게임용')
    spec = {'하혁': 8, '창욱': 6, '동언': 6, '정민': 6, '태웅': 5, '수효': 4, '의진': 3, '상현': 3, '광욱': 2, '혁준': 1}
    k = 0
    def mk(path, label):
        nonlocal k; k += 1
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im = Image.new('RGB', (200, 200), ((k * 53) % 255, (k * 97) % 255, (k * 31) % 255))
        ImageDraw.Draw(im).text((10, 90), label, fill='white'); im.save(path)
    for p, n in spec.items():
        for i in range(1, n + 1): mk(os.path.join(root, p, f'{i:02d}.jpg'), f'{p}{i}')
    mk(os.path.join(root, '하혁', '포즈.jpg'), 'pose1'); mk(os.path.join(root, '창욱', '포즈.jpg'), 'pose2')
    for f in ['하혁 닮음_1', '하혁 닮음_2', '창욱 닮음_1', '민재 닮음_1', '이재명_1', '이재명_2']:
        mk(os.path.join(root, '기타', f + '.jpg'), f)
    return root


def check_seq(seq, L):
    errs = []
    per = {}
    for i, x in enumerate(seq):
        if x.get('k', '').startswith('like:'):
            j = x.get('like')
            if j is None or not (i - 3 <= j <= i - 1): errs.append(f'{i}: 닮은꼴이 원본 바로 뒤가 아님')
            elif seq[j].get('rep'): errs.append(f'{i}: 닮은꼴 앞이 첫 등장이 아님')
            elif not x['p'].startswith(seq[j]['p']): errs.append(f'{i}: 닮은꼴 대상 불일치 {x["p"]} / {seq[j]["p"]}')
            continue
        per[x['p']] = per.get(x['p'], 0) + 1
        if x.get('rep'):
            f = seq[x['of']]
            if f['p'] != x['p'] or f.get('rep'): errs.append(f'{i}: of 잘못됨')
    over = {p: c for p, c in per.items() if c > 3}
    if over: errs.append(f'3번 초과 {over}')
    poses = [i for i, x in enumerate(seq) if '%ED%8F%AC%EC%A6%88' in x['u'] or '포즈' in x['u']]
    if L >= 12 and len(poses) == 2 and poses[1] != poses[0] + 1: errs.append(f'포즈가 연속 아님 {poses}')
    if L >= 12 and len(poses) != 2: errs.append(f'포즈 {len(poses)}장')
    return errs, poses


async def main():
    pdir = os.environ.get('PHOTO_DIR') or fake_dir()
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
        await d.evaluate("localStorage.clear();indexedDB.deleteDatabase('party_photos')"); await d.reload(); await d.wait_for_timeout(600)
        await d.set_input_files('[data-pin]', pdir); await d.wait_for_timeout(1500)
        print('cover:', await d.inner_text('[data-ptxt]'))
        st = lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        lp = (await st()).get('lp'); print('lp', lp)
        assert lp and lp['n'] > 0
        # 새로고침해도 유지
        await d.reload(); await d.wait_for_timeout(1200)
        txt = await d.inner_text('[data-ptxt]'); print('after reload:', txt)
        assert '불러옴' in txt
        await d.click('[data-start]')
        h = await page(BASE + '?mode=host&key=party1212&mock', 390, 844)
        pl = await page(BASE + '?mock&slot=0', 390, 844); await pl.wait_for_timeout(300)
        await pl.fill('#nm', '민수'); await pl.click('[data-c=join]'); await d.wait_for_timeout(500)
        await h.evaluate("document.querySelector('[data-c=go][data-v=mont]').click()"); await h.wait_for_timeout(600)
        await h.click('.stage [data-c=rulesEnd]'); await h.wait_for_timeout(500)
        await h.click('.stage [data-c=pracEnd]'); await h.wait_for_timeout(500)
        await h.click('[data-c=mset][data-v=\'{"src":"photo"}\']'); await h.wait_for_timeout(400)
        await h.click('[data-c=mset][data-v=\'{"alt":true}\']'); await h.wait_for_timeout(400)
        await h.click('[data-c=mset][data-v=\'{"len":30}\']'); await h.wait_for_timeout(400)
        note = await h.inner_text('.stage'); print('host:', ' '.join(note.split())[:300])
        await h.screenshot(path='lp_host_setup.png')
        bad = 0
        # buildSeq 는 모듈 스코프라 직접 못 부르니 실제 시작으로 여러 번 확인
        for t in range(6):
            await h.click('[data-c=mstart]'); await h.wait_for_timeout(700)
            m = (await st())['mont']; seq = m['seq']
            e, poses = check_seq(seq, 30)
            print(f'run{t}: len {len(seq)} reps {sum(1 for x in seq if x.get("rep"))} likes {[i for i,x in enumerate(seq) if x.get("k","").startswith("like:")]} poses {poses}', e or 'OK')
            if e: bad += 1
            if t == 0:
                await d.wait_for_timeout(3500); await d.screenshot(path='lp_run.png'); await h.screenshot(path='lp_host_run.png')
            await h.click('[data-c=mstop]'); await h.wait_for_timeout(400)
            await h.click('[data-c=mset][data-v=\'{"rv":true}\']'); await h.wait_for_timeout(500)
            if t == 0: await d.screenshot(path='lp_review.png')
            await h.click('[data-c=mset][data-v=\'{"ph":"setup"}\']'); await h.wait_for_timeout(400)
        # 3라운드: 개수 이어서, 라운드마다 다른 사진
        NEXT = '[data-c=mstart][data-v=\'{"keep":true}\']'
        await h.click('[data-c=mset][data-v=\'{"len":20}\']'); await h.wait_for_timeout(300)
        await h.click('[data-c=mstart]'); await h.wait_for_timeout(600)
        m = (await st())['mont']; assert m['rd'] == 1, m.get('rd')
        await h.click('[data-c=mstop]'); await h.wait_for_timeout(400)
        seen = set(x['u'] for x in m['seq'])
        for r in (2, 3):
            await h.click(NEXT); await h.wait_for_timeout(600)
            m = (await st())['mont']; assert m['rd'] == r, m.get('rd')
            cur = [x['u'] for x in m['seq']]
            overlap = [u for u in cur if u in seen]
            print(f'round {r}: len {len(cur)} 이전 라운드와 겹친 사진 {len(overlap)}', 'pose' if any('포즈' in u for u in cur) else '')
            seen |= set(cur)
            await h.click('[data-c=mstop]'); await h.wait_for_timeout(400)
        assert await h.locator(NEXT).count() == 0, '3라운드 뒤에는 다음 라운드 버튼 없음'
        await h.screenshot(path='lp_host_r3.png')
        print('errors', errs)
        assert not errs and not bad
        print('OK')
        await b.close()

asyncio.run(main())
