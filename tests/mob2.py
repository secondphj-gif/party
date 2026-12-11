import asyncio,json,sys
from playwright.async_api import async_playwright
import os
BASE=os.environ.get('BASE','http://localhost:8768/index.html')
CHR={'executable_path':os.environ['CHROME']} if os.environ.get('CHROME') else {}
DEV=sys.argv[1]; TAG=DEV.replace(' ','_')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(**CHR,args=['--no-sandbox'])
        dev=dict(p.devices[DEV]); dev.pop('default_browser_type',None)
        ctx=await b.new_context(**dev); errs=[]; issues=[]
        async def page(url,size=None):
            pg=await ctx.new_page()
            if size: await pg.set_viewport_size(size)
            pg.on('pageerror',lambda e:errs.append(url[-22:]+' '+str(e))); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
            await pg.goto(url); return pg
        d=await page(BASE+'?mode=display&key=party1212&mock',{'width':1280,'height':760})
        await d.evaluate("localStorage.clear()"); await d.reload(); await d.wait_for_timeout(300); await d.tap('.cover button',force=True)
        h=await page(BASE+'?mode=host&key=party1212&mock')
        ps=[]
        for i,n in enumerate(['민수','지영','철수']):
            pg=await page(BASE+f'?mock&slot={i}'); await pg.wait_for_timeout(250)
            if i==0: await pg.screenshot(path=f'{TAG}_join.png')
            await pg.fill('#nm',n); await pg.locator('#nm').press('Enter'); ps.append(pg)
        await d.wait_for_timeout(500)
        st=lambda: d.evaluate("JSON.parse(localStorage.getItem('mockdb_party')).state")
        async def check(pg,name):
            r=await pg.evaluate("""()=>{const W=innerWidth;const over=document.documentElement.scrollWidth>W+1;
              const small=[...document.querySelectorAll('button')].filter(b=>{const r=b.getBoundingClientRect();return r.width>0&&(r.height<40||r.width<40)}).map(b=>b.textContent.trim().slice(0,12));
              const cut=[...document.querySelectorAll('.q,.big,.banner,.buzz,.word')].filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.textContent.trim().slice(0,15));
              return {over,small,cut,W}}""")
            if r['over'] or r['small'] or r['cut']: issues.append((name,r))
            await pg.screenshot(path=f'{TAG}_{name}.png')
        async def ht(sel,w=300):
            await h.tap(sel,force=True); await h.wait_for_timeout(w)
            if await h.locator('.stage [data-c=rulesEnd]').count():
                await h.tap('.stage [data-c=rulesEnd]',force=True); await h.wait_for_timeout(w)
            if ('go]' in sel or 'next]' in sel or 'dready]' in sel) and await h.locator('.stage [data-c=pracEnd]').count():
                await h.tap('.stage [data-c=pracEnd]',force=True); await h.wait_for_timeout(w)
        async def pt(i,sel,w=300): await ps[i].tap(sel,force=True); await ps[i].wait_for_timeout(w)
        print('joined',(await ps[2].inner_text('#app'))[:12].replace('\n',' '))
        await check(h,'host_lobby')
        await ht('.stage [data-c=go][data-v=intro]',400); await ht('.stage [data-c=go][data-v=cho]',500)
        await check(ps[1],'p_cho')
        await pt(0,'[data-c=buzz]'); await check(ps[0],'p_cho_mine'); await check(h,'host_buzz')
        await ht('[data-c=judge][data-v=no]'); await pt(1,'[data-c=buzz]'); await ht('[data-c=judge][data-v=ok]')
        s=await st(); print('cho cnt',s['cnt'],'locked',s.get('locked'))
        await ht('[data-c=end]'); await check(h,'host_board'); await ht('[data-c=award]'); await ht('[data-c=next]')
        # quiz mc
        for _ in range(5): await ht('[data-c=q][data-v="1"]',250)
        await check(ps[2],'p_quiz')
        await ht('[data-c=end]'); await ht('[data-c=award]'); await ht('[data-c=next]')
        # dict with Enter submit
        await ht('[data-c=dstart][data-v="40"]',500)
        await ps[0].tap('#dict'); await ps[0].keyboard.type('웬일로 오늘은 왠지 일이 금세 끝났다'); await check(ps[0],'p_dict')
        await ps[0].locator('#dict').press('Enter'); await ps[0].wait_for_timeout(400)
        await ps[1].fill('#dict','몇날 며칠을'); await pt(1,'[data-c=dsub]')
        await ht('[data-c=dgrade]',500); s=await st(); print('dict res',{k:v['ok'] for k,v in (s['dict'].get('res') or {}).items()})
        await check(ps[0],'p_dict_done')
        await ht('[data-c=end]'); await ht('[data-c=award]'); await ht('[data-c=next]'); await ht('[data-c=end]'); await ht('[data-c=award]'); await ht('[data-c=next]')
        # mont
        await ht('[data-c=mset][data-v=\'{"len":20}\']'); await ht('[data-c=mset][data-v=\'{"speed":2}\']'); await ht('[data-c=mstart]',3400)
        shot=False
        for _ in range(45):
            s=await st(); m=s['mont']
            if m['ph']!='run': break
            if m.get('started') and m['seq'][m['i']].get('rep'):
                try: await ps[2].tap('[data-c=mbuzz]',force=True,timeout=400)
                except Exception: pass
                if not shot: await check(ps[2],'p_mont'); await check(h,'host_mont'); shot=True
            await d.wait_for_timeout(600)
        s=await st(); print('mont cnt',s['cnt'])
        await ht('[data-c=end]'); await ht('[data-c=award]'); await ht('[data-c=next]')
        # speed
        await ht('[data-c=sprandom]'); s=await st(); team=s['sp']['team']
        pl=json.loads(await d.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('mockdb_party')).players)")); ids=list(pl.keys())
        t0=[k for k in ids if team.get(k)==0]
        await check(h,'host_speed_setup')
        await ht(f'[data-c=spset][data-v=\'{{"exp":"{t0[0]}"}}\']'); await ht('[data-c=spgo]',500)
        ex=ids.index(t0[0]); await check(ps[ex],'p_speed_exp')
        oth=[ids.index(k) for k in ids if team.get(k)==1]
        if oth: await check(ps[oth[0]],'p_speed_other')
        await pt(ex,'[data-c=act][data-v=ok]'); await pt(ex,'[data-c=act][data-v=ok]')
        s=await st(); print('speed got',len(s['sp']['got']))
        await ht('[data-c=spstop]'); await ht('[data-c=end]'); await ht('[data-c=award]'); await ht('[data-c=next]')
        await ht('[data-c=go][data-v=drop]'); await ht('[data-c=dset][data-v=\'{"intv":1.5}\']'); await ht('.stage [data-c=rules]'); await check(ps[1],'p_drop_rules'); await ht('[data-c=dready]'); await ht('[data-c=dgo]',4800)
        await check(ps[1],'p_drop'); await pt(1,'[data-c=press]',1600); await pt(0,'[data-c=press]')
        await check(ps[1],'p_drop_pressed')
        for _ in range(90):
            if (await st())['drop']['ph']!='count': break
            await d.wait_for_timeout(500)
        s=await st(); print('drop r1',[(pl[x['who']]['name'],x['amt']) for x in s['drop']['log'][0].get('ps',[])])
        print('ISSUES',json.dumps(issues,ensure_ascii=False)); print('ERR',errs)
        await b.close()
asyncio.run(main())
