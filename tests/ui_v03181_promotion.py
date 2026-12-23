"""v0.31.81 : promouvoir des vétérans depuis la cité et depuis le panneau d'unité."""
import asyncio, os, http.server, threading, functools
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, 'tests', 'shots')
FAIL = []
def ok(c, w):
    print(('OK   ' if c else 'ÉCHEC') + ' ' + w, flush=True)
    if not c: FAIL.append(w)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def handle(self):
        try: super().handle()
        except (ConnectionResetError, BrokenPipeError): pass

async def main():
    os.makedirs(SHOTS, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=os.path.join(ROOT, 'dist', 'arcanes')))
    threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
    async with async_playwright() as p:
        b = await p.chromium.launch(); ctx = await b.new_context(viewport={'width': 1400, 'height': 950}, locale='fr-FR')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://127.0.0.1:%d/index.html' % port); await pg.wait_for_selector('.title-screen', timeout=30000); await pg.wait_for_timeout(300)
        await pg.evaluate("() => { Sfx.play = () => {}; Music.jingle = () => true; UI.closeAll(); Setup.newGame(); }"); await pg.wait_for_timeout(400)
        await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", 11)   # Célestine, Hauts-Hommes
        await pg.click('#ng-go')
        for _ in range(60):
            await pg.wait_for_timeout(500)
            if await pg.evaluate("!!(App.game && App.me())"): break
        for _ in range(40):   # la fenêtre de recherche du premier tour s'ouvre d'elle-même
            await pg.wait_for_timeout(500)
            if await pg.evaluate("UI.modals.length > 0"): break
        await pg.evaluate("UI.closeAll()"); await pg.wait_for_timeout(500)
        r = await pg.evaluate("""() => { UI.closeAll(); const g = App.game, me = App.me(), c = g.cities[me.fortress]; me.gold = 500;
          for (const b of ['barracks', 'smithy', 'stables', 'armory', 'fightersGuild']) c.buildings[b] = true;
          const T = en => DATA.races.highmen.units.find(x => DATA.units[x].en === en);
          const mk = (t, xp, dmg) => Units.create(g, t, me.id, c.plane, c.x, c.y, { xp, dmg: dmg || 0 }).id;
          window._v = [mk(T('Spearmen'), 75), mk(T('Bowmen'), 64, 2), mk(T('Swordsmen'), 130)]; MapView.bumpVis(); App.refresh(); CityUI.open(c.id); return Game.promotable(g, c).length; }""")
        await pg.wait_for_timeout(600)
        n = await pg.evaluate("document.querySelector('#cty-promo') && document.querySelector('#cty-promo').textContent")
        ok(n == 'Promouvoir (%d)' % r and r >= 2, 'la cité propose « %s »' % n)
        await pg.locator('#cty-promo').scroll_into_view_if_needed(); await pg.screenshot(path=os.path.join(SHOTS, '03181-cite.png'))
        await pg.click('#cty-promo'); await pg.wait_for_timeout(500)
        rows = await pg.evaluate("[...document.querySelectorAll('.list.promo .row')].map(e => e.textContent)"); ok(len(rows) >= 3, 'la liste des promotions (%d lignes)' % len(rows))
        ok(any('moitié de l' in x for x in rows) and any('Grade conservé' in x for x in rows), 'chaque ligne dit ce que devient l\'expérience')
        await pg.locator('.list.promo .row').first.hover(); await pg.wait_for_timeout(500); await pg.screenshot(path=os.path.join(SHOTS, '03181-liste.png'))
        g0 = await pg.evaluate("App.me().gold")
        await pg.evaluate("() => [...document.querySelectorAll('.list.promo .row')].find(e => e.textContent.includes('Cavaliers')).click()"); await pg.wait_for_timeout(400)
        r2 = await pg.evaluate("({ t: window._v.map(id => App.game.units[id].type), g: App.me().gold, open: !!document.querySelector('.list.promo'), rows: document.querySelectorAll('.list.promo .row').length, txt: document.querySelector('#promo-gold') && document.querySelector('#promo-gold').textContent })")
        ok('HighMenCavalry' in r2['t'] and r2['g'] < g0 and r2['open'] and r2['rows'] < len(rows), 'une promotion faite, la liste reste ouverte pour les autres (%r)' % r2)
        ok(str(r2['g']) in (r2['txt'] or ''), 'le trésor affiché suit')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(400)
        n2 = await pg.evaluate("document.querySelector('#cty-promo') ? document.querySelector('#cty-promo').textContent : ''"); ok(n2 != n, 'la cité a suivi : « %s »' % n2)
        # depuis la carte : le bouton du panneau d'unité
        await pg.evaluate("() => { UI.closeAll(); const c = App.game.cities[App.me().fortress]; App.selectTile(c.plane, c.x, c.y, [window._v[2]]); App.refresh(); }"); await pg.wait_for_timeout(500)
        ok(await pg.evaluate("[...document.querySelectorAll('button')].some(x => x.textContent.trim() === 'Promouvoir')"), 'le panneau d\'unité propose Promouvoir')
        await pg.evaluate("() => [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Promouvoir').click()"); await pg.wait_for_timeout(400)
        ok(await pg.evaluate("document.querySelectorAll('.list.promo .row').length") >= 1, 'et ouvre la liste de cette unité')
        await pg.evaluate("() => document.querySelector('.list.promo .row').click()"); await pg.wait_for_timeout(300)
        ok(not await pg.evaluate("!!document.querySelector('.list.promo')"), 'une seule unité : la fenêtre se ferme après')
        ok(not errs, 'aucune erreur de page' + (' : ' + ' | '.join(errs[:3]) if errs else ''))
        await b.close()
    srv.shutdown()
    if FAIL: raise SystemExit(1)

asyncio.run(main())
