"""test.html 실제 Firebase 점검 (반드시 ntest- 로 시작하는 방만 사용).

검증 항목:
- 큰 화면(room=ntest-...)과 test.html(가상 참가자 9명)을 실제 Firebase로 연결
- 큰 화면에 9명이 모두 들어오는지 확인
- 큰 화면 로비 및 test.html 참가 QR 주소에 room=ntest-... 가 붙는지 확인
- 종료 시 가상 참가자를 닫고 사회자 화면의 전체 초기화(reset)로 방을 완전히 비움
"""
import asyncio, os, sys
from playwright.async_api import async_playwright

ORIGIN = os.environ.get('ORIGIN', 'http://localhost:8768')
ROOM = sys.argv[1] if len(sys.argv) > 1 else 'ntest-1212a'
assert ROOM.startswith('ntest-'), f'안전장치: 방 이름은 ntest- 로 시작해야 합니다: {ROOM}'
CHR = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}
EXPECTED_9 = ['민수', '지영', '철수', '영희', '수진', '동훈', '태호', '은지', '서연']


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(
            **CHR,
            args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'],
        )
        ctx = await b.new_context()
        errs = []

        async def page(url, w, h):
            pg = await ctx.new_page()
            await pg.set_viewport_size({'width': w, 'height': h})
            pg.on('pageerror', lambda e: errs.append(url[-30:] + ' ' + str(e)))
            pg.on('dialog', lambda dlg: asyncio.ensure_future(dlg.accept()))
            await pg.goto(url)
            return pg

        # 1. test.html 열고 방 이름 ntest-... 설정
        th = await page(f'{ORIGIN}/test.html', 1440, 900)
        await th.wait_for_timeout(800)
        await th.fill('#room', ROOM)
        await th.wait_for_timeout(300)

        disp_href = await th.get_attribute('#lDisp', 'href')
        host_href = await th.get_attribute('#lHost', 'href')
        play_href = await th.get_attribute('#lPlay', 'href')
        purl_txt = await th.inner_text('#purl')
        th_qr_svg = await th.locator('#qr svg').count()
        print('test.html links:', {
            'disp': disp_href, 'host': host_href, 'play': play_href,
            'purl': purl_txt, 'qr_svg': th_qr_svg,
        })
        assert f'room={ROOM}' in disp_href and f'room={ROOM}' in host_href and f'room={ROOM}' in play_href
        assert f'room={ROOM}' in purl_txt
        assert th_qr_svg == 1, 'test.html QR SVG 미생성'

        d = h = None
        try:
            # 2. 큰 화면 열기 (실제 Firebase, mock 없음)
            d = await page(disp_href, 1280, 760)
            await d.wait_for_selector('[data-start]', timeout=15000)
            await d.click('[data-start]')
            await d.wait_for_selector('.lobby .url', timeout=15000)

            disp_url_txt = await d.inner_text('.lobby .url')
            disp_qr_svg = await d.locator('#qr svg').count()
            top_txt = await d.inner_text('.top')
            print('display lobby:', {'url': disp_url_txt, 'qr_svg': disp_qr_svg, 'top': top_txt})
            assert f'room={ROOM}' in disp_url_txt, f'큰 화면 QR 주소에 room 누락: {disp_url_txt}'
            assert disp_qr_svg == 1, '큰 화면 QR SVG 미생성'
            assert '테스트 모드' not in top_txt, '실제 Firebase 모드가 아니라 mock 모드로 열림'

            # 3. 사회자 화면 열기
            h = await page(host_href, 390, 844)
            await h.wait_for_selector('.stage .q', timeout=15000)

            # 4. test.html에서 가상 참가자 9명 띄우기
            await th.fill('#n', '9')
            await th.click('#go')

            # 큰 화면에 9명 모두 들어올 때까지 대기 (최대 30초)
            names = []
            for _ in range(60):
                names = await d.evaluate("[...document.querySelectorAll('.lobby .tile span')].map(e => e.textContent.trim())")
                if len(names) >= 9:
                    break
                await d.wait_for_timeout(500)
            disp_top_after = await d.inner_text('.top')
            host_q = await h.inner_text('.stage .q')
            print('joined:', {'count': len(names), 'names': names, 'disp_top': disp_top_after, 'host_q': host_q})
            assert len(names) == 9, f'9명 입장 실패: {len(names)}명 ({names})'
            assert set(names) == set(EXPECTED_9), f'이름 불일치: {names}'
            assert '참가자 9명' in disp_top_after
            assert '입장 9명' in host_q

            await d.screenshot(path='live_display_9.png')
            await th.screenshot(path='live_test_html_9.png')

        finally:
            # 5. 가상 참가자 iframe 제거 후 사회자 전체 초기화로 방 비우기
            try:
                await th.click('#clr')
                await th.wait_for_timeout(600)
            except Exception as e:
                print('clr warn:', e)
            if h is not None:
                try:
                    if not await h.locator('details#more[open]').count():
                        await h.click('details#more summary')
                        await h.wait_for_timeout(300)
                    await h.click('[data-c=reset]')
                    await h.wait_for_timeout(3000)
                    # 큰 화면이 wipe 후 reload 되므로 대기 후 확인
                    if d is not None:
                        await d.wait_for_selector('[data-start]', timeout=15000)
                        await d.click('[data-start]')
                        await d.wait_for_timeout(1500)
                        after_reset_names = await d.evaluate("[...document.querySelectorAll('.lobby .tile span')].map(e => e.textContent.trim())")
                        after_reset_top = await d.inner_text('.top')
                        print('after reset:', {'count': len(after_reset_names), 'top': after_reset_top})
                        assert len(after_reset_names) == 0, f'초기화 후에도 참가자 남음: {after_reset_names}'
                except Exception as e:
                    print('reset cleanup error:', e)
                    raise

        print('ERR', errs)
        assert not errs, f'pageerrors: {errs}'
        print('OK')
        await b.close()


asyncio.run(main())
