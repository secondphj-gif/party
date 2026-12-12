"""몽타주 25장 3라운드 전체 진행 점검 (3c, mock 모드, 가짜 사진 전용).

검증 항목:
- 25장씩 3라운드 끝까지 자연 종료(mstop 미사용)
- 참가자 3명이 다시 나온 얼굴에 누르기(+1 / 늦으면 0), 처음 나온 얼굴에 일부러 누르기(-1)
- 라운드 간 개수 이어서 합산, 각 라운드 정답 풀이 화면(.rvt, .rvt.rep, .rvt.bad) 확인
- 3라운드 종료 후 점수판 5·4·3 포인트 제안 및 확정 반영 확인
"""
import asyncio, json, os, tempfile
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw

BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}


def fake_dir():
    root = os.path.join(tempfile.mkdtemp(), '사진_게임용')
    spec = {'하혁': 9, '창욱': 7, '동언': 7, '정민': 7, '태웅': 6, '수효': 5, '의진': 4, '상현': 4, '광욱': 3, '혁준': 3}
    k = 0
    def mk(path, label):
        nonlocal k; k += 1
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im = Image.new('RGB', (200, 200), ((k * 53) % 255, (k * 97) % 255, (k * 31) % 255))
        ImageDraw.Draw(im).text((10, 90), label, fill='white')
        im.save(path)
    for p, n in spec.items():
        for i in range(1, n + 1):
            mk(os.path.join(root, p, f'{i:02d}.jpg'), f'{p}{i}')
    mk(os.path.join(root, '하혁', '포즈.jpg'), 'pose1')
    mk(os.path.join(root, '창욱', '포즈.jpg'), 'pose2')
    for f in ['하혁 닮음_1', '하혁 닮음_2', '창욱 닮음_1', '이재명_1', '이재명_2']:
        mk(os.path.join(root, '기타', f + '.jpg'), f)
    return root


async def main():
    pdir = fake_dir()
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
            pg.on('pageerror', lambda e: errs.append(url[-26:] + ' ' + str(e)))
            pg.on('dialog', lambda dlg: asyncio.ensure_future(dlg.accept()))
            await pg.goto(url)
            return pg

        d = await page(BASE + '?mode=display&key=party1212&mock', 1280, 760)
        await d.evaluate("localStorage.clear();indexedDB.deleteDatabase('party_photos')")
        await d.reload()
        await d.wait_for_timeout(600)
        await d.set_input_files('[data-pin]', pdir)
        await d.wait_for_timeout(1500)
        await d.click('[data-start]')

        h = await page(BASE + '?mode=host&key=party1212&mock', 390, 844)
        ps = []
        for i, n in enumerate(['민수', '지영', '철수']):
            pg = await page(BASE + f'?mock&slot={i}', 390, 844)
            await pg.wait_for_timeout(200)
            await pg.fill('#nm', n)
            await pg.click('[data-c=join]')
            ps.append(pg)
        await d.wait_for_timeout(600)

        st = lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        pids = await d.evaluate("""() => {
            const db = JSON.parse(localStorage.getItem('mockdb_party'));
            return Object.fromEntries(Object.entries(db.players).map(([k, v]) => [v.name, k]));
        }""")
        p_ids = [pids['민수'], pids['지영'], pids['철수']]

        await h.evaluate("document.querySelector('[data-c=go][data-v=mont]').click()")
        await h.wait_for_timeout(500)
        await h.click('.stage [data-c=rulesEnd]')
        await h.wait_for_timeout(400)
        await h.click('.stage [data-c=pracEnd]')
        await h.wait_for_timeout(500)

        # 기본값이 25장인지 확인 후, 속도 2초 설정
        s0 = await st()
        print('mont default len:', s0['mont']['len'], 'src:', s0['mont']['src'])
        assert s0['mont']['len'] == 25, f'기본 장수가 25가 아님: {s0["mont"]["len"]}'
        await h.click('[data-c=mset][data-v=\'{"src":"photo"}\']')
        await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"alt":true}\']')
        await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"speed":2}\']')
        await h.wait_for_timeout(300)

        cum_from_logs = {k: 0 for k in p_ids}
        NEXT = '[data-c=mstart][data-v=\'{"keep":true}\']'

        for r in (1, 2, 3):
            if r == 1:
                await h.click('[data-c=mstart]')
            else:
                await h.click(NEXT)
            await d.wait_for_timeout(3200)

            acted = set()
            rep_seen = 0
            wrong_pressed = False

            for _ in range(280):
                s = await st()
                m = s['mont']
                if m['ph'] != 'run':
                    break
                if m.get('started'):
                    idx = m['i']
                    key = (m['run'], idx)
                    if key not in acted:
                        acted.add(key)
                        it = m['seq'][idx]
                        try:
                            if it.get('rep'):
                                # 민수(0) > 지영(1) > 철수(2) 순으로 개수 차등 (+일부 늦게 누름)
                                mod = rep_seen % 7
                                if mod in (0, 1, 2):
                                    await ps[0].click('[data-c=mbuzz]', timeout=500, force=True)
                                    await d.wait_for_timeout(120)
                                    await ps[1].click('[data-c=mbuzz]', timeout=500, force=True)
                                elif mod in (3, 4):
                                    await ps[1].click('[data-c=mbuzz]', timeout=500, force=True)
                                else:
                                    await ps[2].click('[data-c=mbuzz]', timeout=500, force=True)
                                rep_seen += 1
                            elif idx >= 1 and not wrong_pressed:
                                # 처음 나온 얼굴에 철수(2)가 일부러 눌러 -1
                                await ps[2].click('[data-c=mbuzz]', timeout=500, force=True)
                                wrong_pressed = True
                        except Exception:
                            pass
                await d.wait_for_timeout(250)

            await d.wait_for_timeout(600)
            s = await st()
            m = s['mont']
            assert m['ph'] == 'done', f'R{r} 종료 실패: {m["ph"]}'
            assert m['rd'] == r, f'R{r} rd 불일치: {m["rd"]}'
            assert len(m['seq']) == 25 and m['n'] == 25, f'R{r} 25장 아님: len={len(m["seq"])} n={m["n"]}'

            # log 기반 라운드 득실 계산
            r_delta = {k: 0 for k in p_ids}
            hits = lates = wrongs = 0
            for entry in (m.get('log') or []):
                for k, v in ((entry or {}).get('r') or {}).items():
                    if v == 'hit':
                        r_delta[k] += 1; hits += 1
                    elif v == 'late':
                        lates += 1
                    elif v == 'wrong':
                        r_delta[k] -= 1; wrongs += 1
            for k in p_ids:
                cum_from_logs[k] += r_delta[k]

            print(f'R{r} done:', {
                'len': len(m['seq']),
                'reps': sum(1 for x in m['seq'] if x.get('rep')),
                'hits': hits, 'lates': lates, 'wrongs': wrongs,
                'r_delta': {n: r_delta[pids[n]] for n in ('민수', '지영', '철수')},
                'state_cnt': {n: (s.get('cnt') or {}).get(pids[n], 0) for n in ('민수', '지영', '철수')},
                'cum_log': {n: cum_from_logs[pids[n]] for n in ('민수', '지영', '철수')},
            })
            assert wrongs >= 1, f'R{r} 오답(-1) 미발생'
            for k in p_ids:
                assert (s.get('cnt') or {}).get(k, 0) == cum_from_logs[k], (
                    f'R{r} 합산 불일치: state={s.get("cnt")} vs log={cum_from_logs}'
                )

            # 정답 풀이 화면 확인
            await h.click('[data-c=mset][data-v=\'{"rv":true}\']')
            await d.wait_for_timeout(500)
            rv_title = await d.inner_text('.stage .q')
            rv_tiles = await d.locator('.rvt').count()
            rv_reps = await d.locator('.rvt.rep').count()
            rv_bads = await d.locator('.rvt.bad').count()
            print(f'R{r} review:', {'title': rv_title, 'tiles': rv_tiles, 'reps': rv_reps, 'bads': rv_bads})
            assert f'{r}라운드 정답 풀이' in rv_title, rv_title
            assert rv_tiles == 25, rv_tiles
            assert rv_reps == sum(1 for x in m['seq'] if x.get('rep')), rv_reps
            assert rv_bads >= 1, rv_bads
            if r == 3:
                await d.screenshot(path='m3_r3_review.png')
            await h.click('[data-c=mset][data-v=\'{"rv":false}\']')
            await d.wait_for_timeout(300)

        # 3라운드 끝나면 다음 라운드 버튼 없음
        assert await h.locator(NEXT).count() == 0, '3라운드 후에도 다음 라운드 버튼 존재'

        # 점수판 5·4·3 포인트 확인
        await h.click('[data-c=end]')
        await h.wait_for_timeout(500)
        s_board = await st()
        aw = s_board.get('award') or {}
        print('board proposal:', {n: aw.get(pids[n], 0) for n in ('민수', '지영', '철수')},
              'cnt:', {n: s_board['cnt'].get(pids[n], 0) for n in ('민수', '지영', '철수')})
        assert s_board['bf'] == 'mont'
        # 1위 5, 2위 4, 3위(양수면) 3포인트 검증
        ranked = sorted(p_ids, key=lambda k: s_board['cnt'].get(k, 0), reverse=True)
        pts_expected = [5, 4, 3]
        for rank_i, k in enumerate(ranked):
            v = s_board['cnt'].get(k, 0)
            exp_pt = pts_expected[rank_i] if v > 0 else 0
            # 동점이면 같은 순위 포인트
            rk = 1 + sum(1 for x in ranked if s_board['cnt'].get(x, 0) > v)
            exp_pt = pts_expected[rk - 1] if (v > 0 and rk <= 3) else 0
            assert aw.get(k, 0) == exp_pt, f'포인트 제안 오류: {k} cnt={v} rk={rk} got={aw.get(k)} exp={exp_pt}'
        assert aw.get(ranked[0]) == 5 and aw.get(ranked[1]) == 4, f'5·4 포인트 아님: {aw}'
        if s_board['cnt'].get(ranked[2], 0) > 0:
            assert aw.get(ranked[2]) == 3, f'3위 3포인트 아님: {aw}'

        await h.click('[data-c=award]')
        await h.wait_for_timeout(500)
        s_fin = await st()
        print('score after award:', {n: s_fin['score'].get(pids[n], 0) for n in ('민수', '지영', '철수')})
        for k in p_ids:
            assert s_fin['score'].get(k, 0) == aw.get(k, 0)

        print('ERR', errs)
        assert not errs, f'pageerrors: {errs}'
        print('OK')
        await b.close()


asyncio.run(main())
