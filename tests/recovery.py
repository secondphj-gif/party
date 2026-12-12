"""큰 화면 새로고침 중간 복구(3b) & 참가자 재접속(3d) 점검 (mock 모드, 가짜 사진 전용).

검증 항목:
- 3b-1. 몽타주 2라운드 진행 중 display reload → IndexedDB 사진 유지, 개수·라운드 유지 여부, 호스트 재개 가능 여부
- 3b-2. 인물 맞추기 문제 중간 display reload → IndexedDB 사진 유지, 문제 번호·개수·오답 목록 유지 및 이후 제출 정상 동작 여부
- 3d.   참가자 탭 닫았다 같은 slot으로 다시 열기 → 같은 이름·누적 포인트·게임 개수로 복구 및 이어서 참여 가능 여부
"""
import asyncio, json, os, tempfile
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw

BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}
FACE_NAMES = ['침착맨(이말년, 이병건)', '브루노 마스', '페이커(이상혁)', '카리나', '손흥민']


def fake_dir():
    root = os.path.join(tempfile.mkdtemp(), '사진_게임용')
    spec = {'하혁': 8, '창욱': 6, '동언': 6, '정민': 6, '태웅': 5, '수효': 4, '의진': 3, '상현': 3, '광욱': 2, '혁준': 1}
    k = 0
    def mk(path, label, size=(200, 200)):
        nonlocal k; k += 1
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im = Image.new('RGB', size, ((k * 53) % 255, (k * 97) % 255, (k * 31) % 255))
        ImageDraw.Draw(im).text((10, size[1] // 2), label, fill='white')
        im.save(path)
    for p, n in spec.items():
        for i in range(1, n + 1):
            mk(os.path.join(root, p, f'{i:02d}.jpg'), f'{p}{i}')
    mk(os.path.join(root, '하혁', '포즈.jpg'), 'pose1')
    mk(os.path.join(root, '창욱', '포즈.jpg'), 'pose2')
    for f in ['하혁 닮음_1', '하혁 닮음_2', '창욱 닮음_1', '이재명_1', '이재명_2']:
        mk(os.path.join(root, '기타', f + '.jpg'), f)
    for sub in ('조각', '원본'):
        for n in FACE_NAMES:
            mk(os.path.join(root, '인물 맞추기 게임', sub, n + '.jpg'), sub, (600, 400))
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
        await d.wait_for_timeout(1400)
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

        # === 3b-1: 몽타주 2라운드 진행 중 display reload ===
        await h.evaluate("document.querySelector('[data-c=go][data-v=mont]').click()")
        await h.wait_for_timeout(500)
        await h.click('.stage [data-c=rulesEnd]')
        await h.wait_for_timeout(400)
        await h.click('.stage [data-c=pracEnd]')
        await h.wait_for_timeout(500)
        await h.click('[data-c=mset][data-v=\'{"src":"photo"}\']')
        await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"len":20}\']')
        await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"speed":2}\']')
        await h.wait_for_timeout(300)

        # 1라운드 시작 → 최소 1번 정답 맞힌 뒤 종료
        await h.click('[data-c=mstart]')
        await d.wait_for_timeout(3300)
        got_hit = False
        for _ in range(60):
            s = await st()
            m = s['mont']
            if m['ph'] != 'run':
                break
            if m.get('started') and m['seq'][m['i']].get('rep'):
                try:
                    await ps[0].click('[data-c=mbuzz]', timeout=400, force=True)
                    got_hit = True
                except Exception:
                    pass
            if got_hit and (s.get('cnt') or {}).get(pids['민수'], 0) >= 1:
                break
            await d.wait_for_timeout(450)
        await h.click('[data-c=mstop]')
        await h.wait_for_timeout(500)
        s_r1 = await st()
        print('3b-1 after R1:', {'rd': s_r1['mont'].get('rd'), 'cnt': s_r1.get('cnt'), 'ph': s_r1['mont']['ph']})
        assert s_r1['mont'].get('rd') == 1
        assert (s_r1.get('cnt') or {}).get(pids['민수'], 0) >= 1

        # 2라운드 시작 (keep:true) → 진행 중 슬라이드 2 이상 도달 시 reload
        await h.click('[data-c=mstart][data-v=\'{"keep":true}\']')
        await d.wait_for_timeout(3300)
        for _ in range(30):
            s = await st()
            m = s['mont']
            if m['ph'] == 'run' and m.get('started') and m['i'] >= 2:
                break
            await d.wait_for_timeout(400)
        s_before_mont = await st()
        print('3b-1 before reload (R2 run):', {
            'rd': s_before_mont['mont'].get('rd'),
            'ph': s_before_mont['mont'].get('ph'),
            'i': s_before_mont['mont'].get('i'),
            'cnt': s_before_mont.get('cnt'),
            'lp': s_before_mont.get('lp'),
            'pu_len': len(s_before_mont['mont'].get('pu') or []),
        })

        # Display 새로고침!
        await d.reload()
        await d.wait_for_timeout(1200)
        cov_txt = await d.inner_text('[data-ptxt]')
        await d.click('[data-start]')
        await d.wait_for_timeout(700)
        s_after_mont = await st()
        host_btns = await h.evaluate("""() => [...document.querySelectorAll('.stage button')].map(b => ({
            text: b.textContent.trim(), c: b.dataset.c, v: b.dataset.v
        }))""")
        print('3b-1 after reload:', json.dumps({
            'cov_txt': cov_txt,
            'rd': s_after_mont['mont'].get('rd'),
            'ph': s_after_mont['mont'].get('ph'),
            'src': s_after_mont['mont'].get('src'),
            'cnt': s_after_mont.get('cnt'),
            'lp': s_after_mont.get('lp'),
            'pu_len': len(s_after_mont['mont'].get('pu') or []),
            'host_btns': host_btns,
        }, ensure_ascii=False))
        assert '불러옴' in cov_txt, f'IndexedDB 사진 복원 실패: {cov_txt}'
        assert s_after_mont.get('cnt') == s_before_mont.get('cnt'), 'reload 직후 cnt 손실'
        assert s_after_mont['mont'].get('rd') == 2, 'reload 직후 rd 손실'

        # 고침: 새로고침 뒤 같은 라운드를 이어서 진행해야 함 (setup으로 되돌아가지 않음)
        assert s_after_mont['mont'].get('ph') == 'run', '새로고침 뒤 라운드가 이어지지 않음'
        i0 = s_after_mont['mont'].get('i')
        await d.wait_for_timeout(6500)
        s_res = await st()
        print('3b-1 resumed:', {'i0': i0, 'i': s_res['mont'].get('i'), 'ph': s_res['mont'].get('ph'), 'rd': s_res['mont'].get('rd')})
        assert s_res['mont'].get('i') > i0 or s_res['mont'].get('ph') == 'done', '새로고침 뒤 슬라이드가 넘어가지 않음'
        assert s_res['mont'].get('rd') == 2
        await h.click('[data-c=mstop]')
        await h.wait_for_timeout(400)

        # 누적 포인트 확보(3d 테스트용): 몽타주 점수 확정
        await h.click('[data-c=end]')
        await h.wait_for_timeout(500)
        await h.fill(f'[data-aw="{pids["민수"]}"]', '5')
        await h.click('[data-c=award]')
        await h.wait_for_timeout(500)
        print('score after award:', (await st()).get('score'))

        # === 3b-2: 인물 맞추기 문제 중간 display reload ===
        await h.evaluate("document.querySelector('[data-c=go][data-v=face]').click()")
        await h.wait_for_timeout(500)
        await h.click('.stage [data-c=rulesEnd]')
        await h.wait_for_timeout(400)
        await h.click('.stage [data-c=pracEnd]')
        await h.wait_for_timeout(500)

        # Q1: 민수 정답 → cnt[민수] = 1
        s = await st()
        q1 = s['fq'][0]
        await ps[0].fill('#fans', q1['n'])
        await ps[0].click('[data-c=fsub]')
        await d.wait_for_timeout(600)
        assert (await st())['cnt'][pids['민수']] == 1

        # Q2로 이동 → 오답 2개 쌓기
        await h.click('[data-c=q][data-v="1"]')
        await h.wait_for_timeout(500)
        s = await st()
        q2 = s['fq'][1]
        await ps[1].fill('#fans', '유재석')
        await ps[1].click('[data-c=fsub]')
        await d.wait_for_timeout(400)
        await ps[2].fill('#fans', '강호동')
        await ps[2].click('[data-c=fsub]')
        await d.wait_for_timeout(500)
        s_before_face = await st()
        print('3b-2 before reload:', {
            'i': s_before_face['i'],
            'cnt': s_before_face['cnt'],
            'fw': s_before_face['fw'],
            'target': q2['n'],
        })

        # Display 새로고침!
        await d.reload()
        await d.wait_for_timeout(1200)
        cov_txt2 = await d.inner_text('[data-ptxt]')
        await d.click('[data-start]')
        await d.wait_for_timeout(700)
        s_after_face = await st()
        disp_info = await d.evaluate("""() => {
            const img = document.querySelector('.fqi img');
            return {
                src: img ? img.getAttribute('src') : null,
                complete: img ? img.complete : false,
                natW: img ? img.naturalWidth : 0,
                fwl: document.querySelector('.fwl')?.textContent || '',
                meta: document.querySelector('.meta')?.textContent || '',
            };
        }""")
        print('3b-2 after reload:', json.dumps({
            'cov_txt': cov_txt2,
            'i': s_after_face['i'],
            'cnt': s_after_face['cnt'],
            'fw': s_after_face['fw'],
            'lp': s_after_face.get('lp'),
            'disp': disp_info,
        }, ensure_ascii=False))
        assert '불러옴' in cov_txt2
        assert s_after_face['i'] == 1, f'문제 번호 유실: {s_after_face["i"]}'
        assert s_after_face['cnt'] == s_before_face['cnt'], f'cnt 유실: {s_after_face["cnt"]}'
        assert [x['t'] for x in s_after_face['fw']] == ['유재석', '강호동'], f'오답 목록 유실: {s_after_face["fw"]}'
        assert disp_info['src'] and disp_info['src'].startswith('blob:') and disp_info['natW'] > 0, f'이미지 미복원: {disp_info}'
        assert '유재석' in disp_info['fwl'] and '강호동' in disp_info['fwl']

        # 새로고침 뒤에도 오답 추가 & 정답 제출이 정상 동작하는지 확인
        await d.wait_for_timeout(1300)
        await ps[1].fill('#fans', '신동엽')
        await ps[1].click('[data-c=fsub]')
        await d.wait_for_timeout(500)
        s_mid = await st()
        assert [x['t'] for x in s_mid['fw']] == ['유재석', '강호동', '신동엽'], s_mid['fw']
        await d.wait_for_timeout(1300)
        await ps[1].fill('#fans', q2['n'])
        await ps[1].click('[data-c=fsub]')
        await d.wait_for_timeout(600)
        s_end = await st()
        assert s_end['rev'] and s_end['fwin'] == pids['지영'] and s_end['cnt'][pids['지영']] == 1
        orig_natW = await d.evaluate("document.querySelector('.fqi img')?.naturalWidth || 0")
        assert orig_natW > 0, '원본 이미지 미표시'
        print('3b-2 post-reload submit OK, orig_natW:', orig_natW)

        # === 3d: 참가자 재접속 (탭 닫았다 같은 slot으로 다시 열기) ===
        await h.click('[data-c=q][data-v="1"]')
        await h.wait_for_timeout(500)
        s_q3 = await st()
        q3 = s_q3['fq'][2]
        await ps[0].close()
        await d.wait_for_timeout(500)

        p0_re = await page(BASE + '?mock&slot=0', 390, 844)
        await p0_re.wait_for_timeout(700)
        re_info = await p0_re.evaluate("""() => ({
            hasJoinInput: !!document.querySelector('#nm'),
            logo: document.querySelector('.top .logo')?.textContent?.trim() || '',
            chips: [...document.querySelectorAll('.top .chip')].map(e => e.textContent.trim()),
            stage: document.querySelector('.stage')?.innerText || '',
            hasFans: !!document.querySelector('#fans'),
        })""")
        print('3d reconnect:', json.dumps(re_info, ensure_ascii=False))
        assert not re_info['hasJoinInput'], '재접속 시 이름 입력 화면이 다시 뜸'
        assert re_info['logo'] == '민수', f'이름 불일치: {re_info["logo"]}'
        assert any('5포인트' in c for c in re_info['chips']), f'누적 포인트 미유지: {re_info["chips"]}'
        assert '맞힌 개수: 1' in re_info['stage'], f'게임 개수 미유지: {re_info["stage"]}'
        assert re_info['hasFans'], '재접속 후 답안 입력칸 없음'

        # 재접속한 탭으로 이어서 정답 제출 → cnt 1 → 2 증가 확인
        await p0_re.fill('#fans', q3['n'])
        await p0_re.click('[data-c=fsub]')
        await d.wait_for_timeout(600)
        s_re = await st()
        print('3d after reconnect submit:', {'cnt': s_re['cnt'], 'fwin': s_re.get('fwin')})
        assert s_re['cnt'][pids['민수']] == 2, f'재접속 후 제출 실패: {s_re["cnt"]}'

        print('ERR', errs)
        assert not errs, f'pageerrors: {errs}'
        print('OK')
        await b.close()


asyncio.run(main())
