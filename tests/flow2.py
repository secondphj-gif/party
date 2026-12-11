import asyncio,json
from playwright.async_api import async_playwright
import os
BASE=os.environ.get('BASE','http://localhost:8768/index.html')
CHR={'executable_path':os.environ['CHROME']} if os.environ.get('CHROME') else {}
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(**CHR,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        ctx=await b.new_context()
        errs=[]
        async def page(url,w,h):
            pg=await ctx.new_page(); await pg.set_viewport_size({'width':w,'height':h})
            pg.on('pageerror',lambda e:errs.append(url+' '+str(e))); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
            await pg.goto(url); return pg
        d=await page(BASE+'?mode=display&key=party1212&mock',1280,760)
        await d.evaluate("localStorage.clear()"); await d.reload(); await d.wait_for_timeout(400)
        await d.click('.cover button')
        h=await page(BASE+'?mode=host&key=party1212&mock',390,844)
        ps=[]
        for i,n in enumerate(['민수','지영','철수']):
            pg=await page(BASE+f'?mock&slot={i}',390,844); await pg.wait_for_timeout(300)
            await pg.fill('#nm',n); await pg.click('[data-c=join]'); ps.append(pg)
        await d.wait_for_timeout(600)
        await d.screenshot(path='lobby.png'); await h.screenshot(path='h_lobby.png')
        st=lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        async def hc(sel,wait=350):
            await h.click(sel); await h.wait_for_timeout(wait)
            if await h.locator('.stage [data-c=rulesEnd]').count():
                await h.click('.stage [data-c=rulesEnd]'); await h.wait_for_timeout(wait)
            if ('go]' in sel or 'next]' in sel) and await h.locator('.stage [data-c=pracEnd]').count():
                await h.click('.stage [data-c=pracEnd]'); await h.wait_for_timeout(wait)
        async def pc(i,sel,wait=350):
            await ps[i].click(sel); await ps[i].wait_for_timeout(wait)
        async def board(award=None):
            await hc('[data-c=end]')
            if award is not None:
                for k,v in award.items():
                    await h.fill(f'[data-aw="{k}"]',str(v))
            await hc('[data-c=award]'); 
        # 1 초성
        await hc('.stage [data-c=go][data-v=intro]',400); await hc('.stage [data-c=go][data-v=cho]',800)
        print('DBG',await d.evaluate("JSON.stringify([JSON.parse(localStorage.getItem('mockdb_party')).state.g, JSON.parse(localStorage.getItem('mockdb_party')).cmds, window.__E])"))
        print('ERRS',errs[:5]);print('P0',(await ps[0].inner_text('#app'))[:80].replace('\n',' '))
        await pc(0,'[data-c=buzz]'); await ps[1].screenshot(path='p_cho_other.png'); await h.screenshot(path='h_cho_buzz.png'); await d.screenshot(path='d_cho_buzz.png')
        await hc('[data-c=judge][data-v=ok]')
        await hc('[data-c=q][data-v="1"]')
        await pc(1,'[data-c=buzz]'); await hc('[data-c=judge][data-v=no]')
        await ps[1].screenshot(path='p_cho_locked.png')
        await pc(2,'[data-c=buzz]'); await hc('[data-c=judge][data-v=ok]')
        await hc('[data-c=q][data-v="1"]'); await pc(0,'[data-c=buzz]'); await hc('[data-c=judge][data-v=ok]')
        s=await st(); print('cho cnt',s['cnt'])
        pid0=list(json.loads(await d.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('mockdb_party')).players)")).keys())[0]
        await board({pid0:7}); await d.screenshot(path='d_board1.png'); await h.screenshot(path='h_board1.png')
        s=await st(); print('score after cho',s['score'])
        await hc('[data-c=next]')
        # 2 상식: go to idx5 (mc)
        for _ in range(5): await hc('[data-c=q][data-v="1"]',150)
        await hc('[data-c=hint][data-v=c]'); await hc('[data-c=hint][data-v=d]'); await hc('[data-c=hint][data-v=e]'); await pc(1,'[data-c=buzz]'); await d.screenshot(path='d_quiz_mc.png'); await ps[2].screenshot(path='p_quiz_hint.png'); await hc('[data-c=judge][data-v=no]')
        await h.screenshot(path='h_quiz_locked.png'); await hc('[data-c=unlockAll]'); print('locked after unlock',(await st()).get('locked'))
        await pc(2,'[data-c=buzz]'); await hc('[data-c=judge][data-v=ok]'); await hc('[data-c=reveal]'); print('judge after reveal visible',await h.locator('[data-c=judge]').count())
        s=await st(); print('quiz cnt',s['cnt'])
        await board(); await hc('[data-c=next]')
        # 3 받아쓰기
        await hc('[data-c=dstart][data-v="40"]'); t1=(await st())['timer']['end']; await hc('[data-c=tplus]'); print('tplus',(await st())['timer']['end']-t1)
        await ps[0].fill('#dict','김장 김치를 담갔더니 손이 얼얼해서 문도 못 잠갔다'); await pc(0,'[data-c=dsub]')
        await ps[1].fill('#dict','김장 김치를 담궜더니 손이 얼얼해서 문도 못잠궜다.'); await pc(1,'[data-c=dsub]')
        await ps[2].screenshot(path='p_dict.png')
        await hc('[data-c=dgrade]'); await d.screenshot(path='d_dict.png')
        s=await st(); print('dict cnt',s.get('cnt'),{k:v.get('acc') for k,v in s['dict']['res'].items()})
        await board(); await hc('[data-c=next]')
        # 4 face (no photos)
        await d.screenshot(path='d_face.png'); await board(); await hc('[data-c=next]')
        # 5 mont
        await hc('[data-c=mset][data-v=\'{"len":20}\']'); await hc('[data-c=mset][data-v=\'{"speed":2}\']')
        await hc('[data-c=mstart]')
        await d.wait_for_timeout(3300)
        shot=False
        for _ in range(60):
            s=await st(); m=s['mont']
            if m['ph']!='run': break
            if m.get('started'):
                it=m['seq'][m['i']]
                key=f"{m['run']}_{m['i']}"
                if it.get('rep'):
                    try:
                        await ps[1].click('[data-c=mbuzz]',timeout=500,force=True); await ps[0].click('[data-c=mbuzz]',timeout=500,force=True)
                    except Exception: pass
                    if not shot: await d.screenshot(path='d_mont.png'); await ps[1].screenshot(path='p_mont.png'); shot=True
                elif m['i']==2:
                    try: await ps[2].click('[data-c=mbuzz]',timeout=500,force=True)
                    except Exception: pass
            await d.wait_for_timeout(700)
        s=await st(); print('mont cnt',s['cnt'],'reps',sum(1 for x in s['mont']['seq'] if x.get('rep')))
        await board(); await hc('[data-c=next]')
        # 6 speed
        await hc('[data-c=sprandom]'); s=await st(); team=s['sp']['team']; print('teams',team)
        pl=json.loads(await d.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('mockdb_party')).players)"))
        ids=list(pl.keys())
        t0=[k for k in ids if team.get(k)==0]; t1=[k for k in ids if team.get(k)==1]
        async def turn(team_idx,mem,n):
            await hc(f'[data-c=spset][data-v=\'{{"turn":{team_idx},"exp":null}}\']')
            await hc(f'[data-c=spset][data-v=\'{{"exp":"{mem}"}}\']')
            await hc('[data-c=spgo]')
            idx=ids.index(mem); 
            await ps[idx].screenshot(path=f'p_speed_exp{team_idx}.png')
            other=[ids.index(k) for k in ids if team.get(k)!=team_idx and team.get(k) is not None]
            if other: await ps[other[0]].screenshot(path=f'p_speed_other{team_idx}.png')
            for _ in range(n): await pc(idx,'[data-c=act][data-v=ok]',250)
            await pc(idx,'[data-c=act][data-v=pass]',250)
            await d.screenshot(path=f'd_speed{team_idx}.png')
            await hc('[data-c=spstop]'); await hc('[data-c=spnext]')
        await turn(0,t0[0],3); await turn(1,t1[0],1)
        s=await st(); print('speed res',s['sp']['res'])
        await hc('[data-c=end]'); await h.screenshot(path='h_board_speed.png'); await hc('[data-c=award]')
        s=await st(); print('score after speed',s['score'])
        await hc('[data-c=next]'); await d.screenshot(path='d_final.png')
        # drop
        await hc('.stage [data-c=go][data-v=drop]'); await d.screenshot(path='d_drop_setup.png')
        await hc('[data-c=dset][data-v=\'{"step":2000}\']'); await hc('[data-c=dset][data-v=\'{"intv":1.5}\']')
        await hc('.stage [data-c=rules]'); await d.screenshot(path='d_drop_rules.png'); await ps[0].screenshot(path='p_drop_rules.png'); await hc('[data-c=dready]'); await hc('.stage [data-c=pracEnd]')
        async def rnd(presses):
            for q in ps: await q.evaluate("(()=>{const f=window.renderFn;window.__rc=0;window.renderFn=()=>{window.__rc++;f()}})()")
            await hc('[data-c=dgo]'); await d.wait_for_timeout(3200)
            print('rc',[await q.evaluate('window.__rc') for q in ps])
            for i,delay in presses:
                await d.wait_for_timeout(delay)
                try: await ps[i].click('[data-c=press]',timeout=2500,force=True)
                except Exception as e: print('press fail',i,str(e)[:300],(await ps[i].inner_text('#app'))[:120].replace('\n',' '),await ps[i].evaluate('document.activeElement.outerHTML.slice(0,80)'))
            for _ in range(40):
                if (await st())['drop']['ph']!='count': break
                await d.wait_for_timeout(500)
            await hc('[data-c=dnext]')
        await rnd([(0,1500),(1,3000)])
        await ps[0].screenshot(path='p_drop_used.png')
        await rnd([(0,500),(2,2000)])
        await rnd([])
        for _ in range(3): await hc('[data-c=drv]',200)
        s=await st(); print('drop log',json.dumps(s['drop']['log'],ensure_ascii=False))
        await d.screenshot(path='d_drop_final.png',full_page=True)
        print('ERR',errs)
        await b.close()
asyncio.run(main())
