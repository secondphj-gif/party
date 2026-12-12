import asyncio,json
from playwright.async_api import async_playwright
import os,tempfile,json as _j
FX=tempfile.mkdtemp()
def _fixture():
    from PIL import Image
    names=['하혁','민수','지영','철수','영희','수진','동훈','태호','은지','서연','준호','미나']
    Image.new('RGB',(300,300),(90,90,160)).save(FX+'/img.png')
    mont=[f'images/mont/{n} ({k}).png' for n in names for k in (1,2)]
    open(FX+'/photos.js','w',encoding='utf-8').write('window.PHOTOS='+_j.dumps({'face':[],'mont':mont},ensure_ascii=False))
_fixture()
BASE=os.environ.get('BASE','http://localhost:8768/index.html')
CHR={'executable_path':os.environ['CHROME']} if os.environ.get('CHROME') else {}
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(**CHR,args=['--no-sandbox']);ctx=await b.new_context()
        async def rt(route):
            u=route.request.url
            if 'photos.js' in u: await route.fulfill(path=FX+'/photos.js',content_type='text/javascript')
            elif '/images/' in u:
                import urllib.parse,re
                n=urllib.parse.unquote(u.split('/')[-1]); await route.fulfill(path=FX+'/img.png',content_type='image/png')
            else: await route.continue_()
        await ctx.route('**/*',rt);errs=[]
        d=await ctx.new_page();d.on('pageerror',lambda e:errs.append(str(e)));d.on('dialog',lambda x:asyncio.ensure_future(x.accept()))
        await d.goto(BASE+'?mode=display&key=party1212&mock');await d.evaluate('localStorage.clear()');await d.reload();await d.wait_for_timeout(400);await d.click('.cover button')
        h=await ctx.new_page();h.on('pageerror',lambda e:errs.append(str(e)));h.on('dialog',lambda x:asyncio.ensure_future(x.accept()));await h.set_viewport_size({'width':390,'height':844});await h.goto(BASE+'?mode=host&key=party1212&mock');await h.wait_for_timeout(500)
        pass
        await h.evaluate("document.querySelector('[data-c=go][data-v=mont]').click()");await h.wait_for_timeout(400)
        if await h.locator('.stage [data-c=rulesEnd]').count(): await h.click('.stage [data-c=rulesEnd]');await h.wait_for_timeout(300)
        if await h.locator('.stage [data-c=pracEnd]').count(): await h.click('.stage [data-c=pracEnd]');await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"src":"photo"}\']');await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"alt":true}\']');await h.wait_for_timeout(300)
        await h.click('[data-c=mset][data-v=\'{"len":20}\']');await h.wait_for_timeout(300)
        await h.screenshot(path=FX+'/h_mont.png')
        await h.click('[data-c=mstart]');await h.wait_for_timeout(600)
        s=json.loads(await d.evaluate("JSON.stringify(JSON.parse(localStorage.getItem('mockdb_party')).state.mont.seq)"))
        print(len(s),[(x.get('p'),x['u'].split('/')[-1],x.get('rep')) for x in s])
        print('ERR',errs);await b.close()
asyncio.run(main())
