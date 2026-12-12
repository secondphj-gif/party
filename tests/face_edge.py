"""인물 맞추기 엣지 케이스 & 레이아웃 점검 (mock 모드, 가짜 사진 전용).

검증 항목:
- 3a-1. 10명 거의 동시 제출: 오답 중복 제거(fnorm 기준), 정답자 1명만 +1, 정답 뒤 제출 무시
- 3a-2. 한글 IME 조합 중 Enter 제출 vs 버튼 제출 동작 확인 (마지막 글자 누락 여부 포함)
- 3e.   1280×760 · 1920×1080에서 조각 / 오답 10개 초과 / 원본 공개 화면 잘림 여부
"""
import asyncio, json, os, tempfile
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw

BASE = os.environ.get('BASE', 'http://localhost:8768/index.html')
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}
PLAYERS = [
    '김민수', '이지영', '박철수', '하혁이최고', '최영희',
    '정수진', '동언이짱짱', '강현우', '조다은', '창욱이멋짐',
]
FACE_NAMES = [
    '침착맨(이말년, 이병건)',
    '브루노 마스',
    '페이커(이상혁)',
    '카리나',
    '손흥민',
    '아이유(이지은)',
]
SIZES = [(1280, 760), (1920, 1080)]


def fake_dir():
    root = os.path.join(tempfile.mkdtemp(), '사진_게임용')
    for sub, size, col in (
        ('조각', (800, 500), (210, 130, 130)),
        ('원본', (800, 600), (130, 210, 150)),
    ):
        d = os.path.join(root, '인물 맞추기 게임', sub)
        os.makedirs(d)
        for n in FACE_NAMES:
            im = Image.new('RGB', size, col)
            ImageDraw.Draw(im).rectangle([20, 20, size[0] - 20, size[1] - 20], outline='white', width=6)
            ImageDraw.Draw(im).text((40, size[1] // 2), f'{sub} TEST', fill='black')
            im.save(os.path.join(d, n + '.jpg'))
    d = os.path.join(root, '하혁')
    os.makedirs(d)
    for i in range(3):
        Image.new('RGB', (120, 120), (i * 50, 40, 80)).save(os.path.join(d, f'0{i}.jpg'))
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
        await d.wait_for_timeout(1200)
        await d.click('[data-start]')

        h = await page(BASE + '?mode=host&key=party1212&mock', 390, 844)
        ps = []
        for i, n in enumerate(PLAYERS):
            pg = await page(BASE + f'?mock&slot={i}', 390, 844)
            await pg.wait_for_timeout(150)
            await pg.fill('#nm', n)
            await pg.click('[data-c=join]')
            ps.append(pg)
        await d.wait_for_timeout(700)

        st = lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        pids = await d.evaluate("""() => {
            const db = JSON.parse(localStorage.getItem('mockdb_party'));
            return Object.fromEntries(Object.entries(db.players).map(([k, v]) => [v.name, k]));
        }""")

        # 인물 맞추기 진입 → 설명 끝 → 연습 끝 → 본게임
        await h.evaluate("document.querySelector('[data-c=go][data-v=face]').click()")
        await h.wait_for_timeout(500)
        await h.click('.stage [data-c=rulesEnd]')
        await h.wait_for_timeout(400)
        await h.click('.stage [data-c=pracEnd]')
        await h.wait_for_timeout(500)

        # === 3a-1: 10명 거의 동시 제출 ===
        s = await st()
        it0 = s['fq'][0]
        print('Q1 target:', it0['n'], it0.get('al'))

        # (1) 10명 동시 오답 제출 (중복 포함: 유재석×3, 강호동×2, 고유×5 → 기대 7개)
        wrong_wave = ['유재석', '유 재석', '유재석!', '강호동', '강 호 동', '신동엽', '이수근', '전현무', '박명수', '정형돈']
        for i, txt in enumerate(wrong_wave):
            await ps[i].fill('#fans', txt)
        await asyncio.gather(*(ps[i].evaluate("document.querySelector('[data-c=fsub]')?.click()") for i in range(10)))
        await d.wait_for_timeout(700)
        s = await st()
        fw_texts = [x['t'] for x in (s.get('fw') or [])]
        print('3a-1 concurrent wrong:', len(fw_texts), fw_texts)
        assert len(fw_texts) == 7, f'오답 중복 제거 실패: {fw_texts}'
        assert not s['rev'] and not s.get('cnt')

        # 쿨다운(1.2초) 대기 후 (2) 10명 동시 혼합 제출 (5명 정답 + 5명 신규 오답)
        await d.wait_for_timeout(1350)
        ans_variants = [
            it0['n'],
            it0['n'].replace(' ', ''),
            (it0.get('al') or [it0['n']])[0],
            it0['n'][0] + ' ' + it0['n'][1:] if len(it0['n']) >= 2 else it0['n'],
            (it0.get('al') or [it0['n']])[-1].replace(' ', ''),
        ]
        mixed_wave = ans_variants + ['김종국', '노홍철', '하동훈', '서장훈', '안정환']
        for i, txt in enumerate(mixed_wave):
            await ps[i].fill('#fans', txt)
        await asyncio.gather(*(ps[i].evaluate("document.querySelector('[data-c=fsub]')?.click()") for i in range(10)))
        await d.wait_for_timeout(700)
        s = await st()
        cnt = s.get('cnt') or {}
        right_pids = {pids[PLAYERS[i]] for i in range(5)}
        print('3a-1 concurrent win:', {'rev': s['rev'], 'fwin': s.get('fwin'), 'cnt': cnt, 'fw_len': len(s.get('fw') or [])})
        assert s['rev'], '정답 공개 안 됨'
        assert s['fwin'] in right_pids, f'정답자 아님: {s["fwin"]}'
        assert sum(cnt.values()) == 1 and len(cnt) == 1 and cnt[s['fwin']] == 1, f'정답자 1명만 +1 위반: {cnt}'

        # (3) 정답 뒤 추가 제출 무시 확인: UI에서 입력칸 사라짐 + 네트워크 지연 도착 가정(fa 직접 push)
        assert await ps[9].locator('#fans').count() == 0, '정답 뒤에도 입력칸이 남아 있음'
        fw_before = list(s.get('fw') or [])
        bk = s['bk']
        late_pid = pids[PLAYERS[9]]
        await ps[9].evaluate("""([bk, pid, ans]) => {
            const bc = new BroadcastChannel('mockdb_party');
            const k = 'fa/' + bk + '/k_late_' + Date.now();
            bc.postMessage([[k, {w: pid, t: ans}], [k + '_w', {w: pid, t: '늦은오답'}]]);
            bc.close();
        }""", [bk, late_pid, it0['n']])
        await d.wait_for_timeout(500)
        s = await st()
        print('3a-1 after late submit:', {'cnt': s.get('cnt'), 'fw_len': len(s.get('fw') or [])})
        assert s['cnt'] == cnt, f'정답 뒤 제출이 개수에 반영됨: {s["cnt"]}'
        assert len(s.get('fw') or []) == len(fw_before), f'정답 뒤 오답이 추가됨: {s.get("fw")}'

        # === 3a-2: 한글 IME 조합 중 Enter 제출 & 버튼 제출 점검 ===
        await h.click('[data-c=q][data-v="1"]')
        await h.wait_for_timeout(500)
        s = await st()
        it1 = s['fq'][1]
        print('Q2 target (IME test):', it1['n'], it1.get('al'))

        cdp = await ctx.new_cdp_session(ps[0])
        await ps[0].click('#fans')
        await ps[0].evaluate("""() => {
            window.__imeLog = [];
            const el = document.querySelector('#fans');
            for (const ev of ['compositionstart', 'compositionupdate', 'compositionend', 'keydown', 'input']) {
                el.addEventListener(ev, e => window.__imeLog.push({
                    type: ev, key: e.key || '', isComposing: !!e.isComposing, val: el.value
                }));
            }
        }""")
        # '가나' 확정 + '다' 조합 중 상태 생성
        await cdp.send('Input.insertText', {'text': '가나'})
        await cdp.send('Input.imeSetComposition', {'text': '다', 'selectionStart': 1, 'selectionEnd': 1})
        val_comp = await ps[0].input_value('#fans')
        # 조합 중 Enter 누르기
        await ps[0].press('#fans', 'Enter')
        await d.wait_for_timeout(500)
        ime_log_1 = await ps[0].evaluate('window.__imeLog.slice()')
        s_after_enter1 = await st()
        fw1 = [x['t'] for x in (s_after_enter1.get('fw') or [])]
        val_after_enter1 = await ps[0].input_value('#fans') if await ps[0].locator('#fans').count() else None
        print('3a-2 IME+Enter1:', json.dumps({
            'val_comp': val_comp, 'val_after': val_after_enter1, 'fw': fw1, 'events': ime_log_1
        }, ensure_ascii=False))

        # 조합 중 상태 다시 만들고 이번엔 제출 버튼 클릭(settle 경로)
        await d.wait_for_timeout(1350)
        await ps[0].fill('#fans', '')
        await ps[0].click('#fans')
        await cdp.send('Input.insertText', {'text': '라마'})
        await cdp.send('Input.imeSetComposition', {'text': '바', 'selectionStart': 1, 'selectionEnd': 1})
        await ps[0].click('[data-c=fsub]')
        await d.wait_for_timeout(600)
        s_after_btn = await st()
        fw2 = [x['t'] for x in (s_after_btn.get('fw') or [])]
        print('3a-2 IME+Click fsub:', json.dumps({'fw': fw2}, ensure_ascii=False))

        # 조합 중 synthetic KeyboardEvent(Enter, isComposing=true)도 확인
        await d.wait_for_timeout(1350)
        await ps[1].click('#fans')
        await ps[1].fill('#fans', '사아자')
        await ps[1].evaluate("""() => {
            const el = document.querySelector('#fans');
            el.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', isComposing: true, bubbles: true, cancelable: true}));
        }""")
        await d.wait_for_timeout(500)
        fw3 = [x['t'] for x in ((await st()).get('fw') or [])]
        print('3a-2 isComposing=true Enter:', json.dumps({'fw': fw3}, ensure_ascii=False))

        # === 3e: 1280×760 · 1920×1080 인물 맞추기 레이아웃 잘림 점검 ===
        await h.click('[data-c=q][data-v="1"]')
        await h.wait_for_timeout(500)
        s = await st()
        it2 = s['fq'][2]
        print('Q3 target (layout test):', it2['n'], it2.get('al'))

        async def snap(tag):
            results = {}
            for w, vh in SIZES:
                await d.set_viewport_size({'width': w, 'height': vh})
                await d.wait_for_timeout(250)
                m = await d.evaluate("""() => {
                    const doc = document.documentElement;
                    const rect = sel => {
                        const el = document.querySelector(sel);
                        if (!el) return null;
                        const r = el.getBoundingClientRect();
                        return {t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height)};
                    };
                    const img = document.querySelector('.fqi img');
                    const sideOver = [...document.querySelectorAll('.side .pc')].filter(el => el.getBoundingClientRect().bottom > innerHeight + 1).length;
                    return {
                        W: innerWidth, H: innerHeight,
                        sw: doc.scrollWidth, sh: doc.scrollHeight,
                        xOver: doc.scrollWidth > innerWidth + 1,
                        yOver: doc.scrollHeight > innerHeight + 1,
                        stage: rect('.stage'),
                        img: rect('.fqi img'),
                        imgNat: img ? [img.naturalWidth, img.naturalHeight] : null,
                        ans: rect('.ans'),
                        fwl: rect('.fwl'),
                        fwlCount: (document.querySelector('.fwl')?.textContent || '').split(',').filter(Boolean).length,
                        sideOver,
                    };
                }""")
                fn = f'fe_{w}x{vh}_{tag}.png'
                await d.screenshot(path=fn)
                results[f'{w}x{vh}'] = m
                print(f'SNAP {fn}', json.dumps(m, ensure_ascii=False))
            await d.set_viewport_size({'width': 1280, 'height': 760})
            return results

        r_empty = await snap('crop_empty')

        # 오답 14개 누적 (10개 초과)
        wrongs14 = [
            '유재석', '강호동', '신동엽', '박명수', '정형돈', '노홍철', '하동훈',
            '김종국', '전현무', '이수근', '서장훈', '안정환', '조세호', '장도연',
        ]
        # 1차: 10명 동시 제출
        for i in range(10):
            await ps[i].fill('#fans', wrongs14[i])
        await asyncio.gather(*(ps[i].click('[data-c=fsub]') for i in range(10)))
        await d.wait_for_timeout(1350)
        # 2차: 4명 추가 제출
        for i in range(4):
            await ps[i].fill('#fans', wrongs14[10 + i])
        await asyncio.gather(*(ps[i].click('[data-c=fsub]') for i in range(4)))
        await d.wait_for_timeout(600)
        s = await st()
        assert len(s['fw']) == 14, f'오답 14개 누적 실패: {len(s["fw"])}'
        r_wrong = await snap('crop_wrong14')

        # 정답 제출 → 원본 공개 + 오답 14개 유지
        await d.wait_for_timeout(1350)
        await ps[5].fill('#fans', it2['n'])
        await ps[5].click('[data-c=fsub]')
        await d.wait_for_timeout(600)
        s = await st()
        assert s['rev'] and s['fwin'], '원본 공개 실패'
        r_rev = await snap('reveal_wrong14')

        print('ERR', errs)
        assert not errs, f'pageerrors: {errs}'
        print('DONE')
        await b.close()


asyncio.run(main())
