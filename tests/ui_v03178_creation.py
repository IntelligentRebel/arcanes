"""v0.31.78 et 0.31.79 : chaque sorcier propose sa race ; les sorts de départ sont tirés au hasard, sauf avec le don Vocation (1 point) ;
un Myrrien peut mener tous les peuples."""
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
        r = await pg.evaluate("""() => { const f = (books, retorts, race, to) => { const st = { books, retorts, race }; Setup.fixRace(st, to); return st.race; };
          return [f({ death: 8 }, ['myrran'], 'orc', true), f({ life: 9 }, [], 'darkelf'), f({ chaos: 10 }, [], 'gnoll'), f({ death: 8 }, ['myrran'], 'orc')]; }""")
        ok(r[0] == 'darkelf' and r[1] in ('highmen', 'halfling') and r[2] == 'gnoll' and r[3] == 'orc', 'prendre ou rendre Myrrien donne une race assortie aux livres, sans défaire un choix (%r)' % r)
        CLIC = "(n) => [...document.querySelectorAll('.retort')].find(e => e.textContent.replace('✓', '').trim().startsWith(n)).click()"
        NB = """() => { const s = [...document.querySelectorAll('.sect')].find(x => x.querySelector('h4') && x.querySelector('h4').textContent === 'Race de la capitale'); return s.querySelectorAll('.retort').length; }"""
        await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", 6)
        ok(await pg.evaluate(NB) == 9, 'sans Myrrien : les 9 peuples d\'Arcanus')
        await pg.evaluate(CLIC, 'Puissance infernale'); await pg.evaluate(CLIC, 'Myrrien')
        ok(await pg.evaluate(NB) == 14 and await pg.evaluate(RACE_ON) == ['Elfes noirs'], 'avec Myrrien : les 14 peuples, un du Miroir proposé')
        await pg.evaluate(CLIC, 'Orques'); await pg.evaluate(CLIC, 'Myrrien')
        ok(await pg.evaluate(RACE_ON) == ['Orques'], 'un peuple d\'Arcanus se choisit et reste')
        await pg.evaluate(CLIC, 'Myrrien'); await pg.evaluate(CLIC, 'Orques')
        await pg.locator('#ng-mtn').scroll_into_view_if_needed(); await pg.screenshot(path=os.path.join(SHOTS, '03179-myrrien.png'))
        await pg.click('#ng-go'); ok(await started(pg), 'la partie d\'un Myrrien à la tête d\'Orques démarre')
        r = await pg.evaluate("() => { const f = App.game.cities[App.me().fortress]; return [f.race, f.plane]; }")
        ok(r == ['orc', 1], 'des Orques sur le Miroir (%r)' % r)
        await open_()
        # 3. sans Vocation : pas de fenêtre, la partie part avec Vorgath et ses Orques, le bon nombre de sorts connus
        await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", 6)
        await pg.click('#ng-go'); await pg.wait_for_timeout(300)
        ok(not await pg.evaluate("!!document.querySelector('.spick')"), 'aucune fenêtre de sorts')
        ok(await started(pg), 'la partie démarre')
        r = await pg.evaluate("""() => { const me = App.me(), g = Magic.guaranteed(9), n = U.sum(Object.values(g)); return { race: App.game.cities[me.fortress].race, n, got: me.known.filter(id => DATA.spells[id].realm === 'death').length }; }""")
        ok(r['race'] == 'orc' and r['got'] == r['n'] and r['n'] > 0, 'Vorgath mène des Orques et connaît ses sorts de départ (%r)' % r)
        # 4. avec Vocation : il coûte un point, donc un prédéfini doit rendre quelque chose ; puis la fenêtre s'ouvre
        await open_()
        await pg.evaluate("(i) => document.querySelectorAll('.wizpick .w')[i].click()", 9)
        await pg.evaluate(CLIC, 'Vocation'); VOC = "() => [...document.querySelectorAll('.retort.on')].some(e => e.textContent.includes('Vocation'))"
        ok(not await pg.evaluate(VOC), 'à 11 points sur 11, Vocation ne se prend pas')
        await pg.evaluate(CLIC, 'Maîtrise de la nature'); await pg.evaluate(CLIC, 'Vocation')
        ok(await pg.evaluate(VOC) and '11 / 11' in await pg.evaluate("document.querySelector('#ng-picks').textContent"), 'un don rendu, Vocation se prend pour 1 point')
        await pg.screenshot(path=os.path.join(SHOTS, '03179-vocation.png'))
        await pg.click('#ng-go'); await pg.wait_for_timeout(500)
        ok(await pg.evaluate("document.querySelectorAll('.spick .s').length") >= 10, 'la fenêtre des sorts s\'ouvre')
        # retour, on rend Vocation : les choix faits ne comptent plus
        await pg.evaluate("() => document.querySelectorAll('.spick .s')[0].click()")
        await pg.evaluate("() => [...document.querySelectorAll('.modal button')].find(x => x.textContent === 'Retour').click()"); await pg.wait_for_timeout(300)
        await pg.evaluate(CLIC, 'Vocation'); await pg.evaluate(CLIC, 'Alchimie')
        SENT = """() => { const o = Game.newGame; let got = 'rien'; Game.newGame = x => { got = JSON.stringify(x.human.startSpells); throw new Error('test'); }; document.querySelector('#ng-go').click(); return new Promise(r => setTimeout(() => { Game.newGame = o; r(got); }, 400)); }"""
        sent = await pg.evaluate(SENT); ok(sent == '{}', 'Vocation rendue, le hasard reprend tout (%s)' % sent)
        ok(not errs, 'aucune erreur de page' + (' : ' + ' | '.join(errs[:3]) if errs else ''))
        await b.close()
    srv.shutdown()
    if FAIL: raise SystemExit(1)

asyncio.run(main())
