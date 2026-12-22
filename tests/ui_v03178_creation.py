"""v0.31.78 : chaque sorcier propose sa race ; les sorts de départ sont tirés au hasard, sauf si l'on coche l'option (gardée d'une partie à l'autre)."""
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

RACE_ON = """() => { const s = [...document.querySelectorAll('.sect')].find(x => x.querySelector('h4') && x.querySelector('h4').textContent === 'Race de la capitale'); return [...s.querySelectorAll('.retort.on')].map(e => e.textContent.replace(' ✦', '')); }"""

async def started(pg):
    for _ in range(60):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("!!(App.game && App.me())"): return True
    return False

async def main():
    os.makedirs(SHOTS, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=os.path.join(ROOT, 'dist', 'arcanes')))
    threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
    async with async_playwright() as p:
        b = await p.chromium.launch(); ctx = await b.new_context(viewport={'width': 1400, 'height': 1000}, locale='fr-FR')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        url = 'http://127.0.0.1:%d/index.html' % port
        async def open_():
            await pg.goto(url); await pg.wait_for_timeout(2500)
            await pg.evaluate("() => { Sfx.play = () => {}; Music.jingle = () => true; UI.closeAll(); Setup.newGame(); }"); await pg.wait_for_timeout(500)
        await open_()
        # 1. chaque sorcier, cliqué, sélectionne sa race, et elle est de son plan
        wiz = await pg.evaluate("DATA.wizards.map(w => ({ n: w.name, r: DATA.races[w.race].name, plane: DATA.races[w.race].plane, my: w.retorts.includes('myrran') }))")
        ok(len(wiz) == 14 and all((w['plane'] == 'myrror') == w['my'] for w in wiz), 'les 14 sorciers ont une race de leur plan')
        ok(await pg.evaluate(RACE_ON) == [wiz[0]['r']], 'à l\'ouverture, la race du premier sorcier')
        bad = []
        for i, w in enumerate(wiz):
            await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", i)
            got = await pg.evaluate(RACE_ON)
            if got != [w['r']]: bad.append((w['n'], got, w['r']))
        ok(not bad, 'un clic sur un sorcier choisit sa race %r' % bad)
        # 2. la race reste modifiable, et Myrrien pris ou rendu donne une race du bon plan qui va avec les livres
        await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", 6)
        await pg.evaluate("() => [...document.querySelectorAll('.retort')].find(e => e.textContent === 'Gnolls').click()")
        ok(await pg.evaluate(RACE_ON) == ['Gnolls'], 'une autre race se choisit à la main')
        r = await pg.evaluate("""() => { const f = (books, retorts, race) => { const st = { books, retorts, race }; Setup.fixRace(st); return st.race; };
          return [f({ death: 8 }, ['myrran'], 'orc'), f({ life: 9 }, [], 'darkelf'), f({ chaos: 10 }, [], 'gnoll')]; }""")
        ok(r[0] == 'darkelf' and r[1] in ('highmen', 'halfling') and r[2] == 'gnoll', 'changer de plan donne une race assortie aux livres (%r)' % r)
        # 3. sans l'option : pas de fenêtre, la partie part avec Vorgath et ses Orques, le bon nombre de sorts connus
        await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", 6)
        ok(not await pg.evaluate("document.querySelector('#ng-spells').checked"), 'l\'option est décochée par défaut')
        await pg.locator('#ng-spells').scroll_into_view_if_needed(); await pg.screenshot(path=os.path.join(SHOTS, '03178-creation.png'))
        await pg.click('#ng-go'); await pg.wait_for_timeout(300)
        ok(not await pg.evaluate("!!document.querySelector('.spick')"), 'aucune fenêtre de sorts')
        ok(await started(pg), 'la partie démarre')
        r = await pg.evaluate("""() => { const me = App.me(), g = Magic.guaranteed(9), n = U.sum(Object.values(g)); return { race: App.game.cities[me.fortress].race, n, got: me.known.filter(id => DATA.spells[id].realm === 'death').length }; }""")
        ok(r['race'] == 'orc' and r['got'] == r['n'] and r['n'] > 0, 'Vorgath mène des Orques et connaît ses sorts de départ (%r)' % r)
        # 4. l'option cochée : la fenêtre revient, et la case est gardée
        await open_()
        await pg.click('#ng-spells'); await open_()
        ok(await pg.evaluate("document.querySelector('#ng-spells').checked"), 'la case reste cochée d\'une partie à l\'autre')
        await pg.click('#ng-go'); await pg.wait_for_timeout(500)
        ok(await pg.evaluate("document.querySelectorAll('.spick .s').length") >= 10, 'la fenêtre des sorts s\'ouvre')
        # retour, on décoche : les choix faits ne comptent plus
        await pg.evaluate("() => document.querySelectorAll('.spick .s')[0].click()")
        await pg.evaluate("() => [...document.querySelectorAll('.modal button')].find(x => x.textContent === 'Retour').click()"); await pg.wait_for_timeout(300)
        await pg.click('#ng-spells')
        sent = await pg.evaluate("""() => { const o = Game.newGame; let got = 'rien'; Game.newGame = x => { got = JSON.stringify(x.human.startSpells); throw new Error('test'); }; document.querySelector('#ng-go').click(); return new Promise(r => setTimeout(() => { Game.newGame = o; r(got); }, 400)); }""")
        ok(sent == '{}', 'décochée après coup, le hasard reprend tout (%s)' % sent)
        ok(not errs, 'aucune erreur de page' + (' : ' + ' | '.join(errs[:3]) if errs else ''))
        await b.close()
    srv.shutdown()
    if FAIL: raise SystemExit(1)

asyncio.run(main())
