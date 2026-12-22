"""v0.31.76 : planches en WebP, carte redessinée seulement quand il faut, territoires et blasons, Miroir lisible, eau animée,
paysages de bataille, et la carte qui reste vivante pendant le tour des rivaux."""
import asyncio, os, http.server, threading, functools
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, 'tests', 'shots'); DIST = os.path.join(ROOT, 'dist', 'arcanes')
FAIL = []
def ok(c, w):
    print(('OK   ' if c else 'ÉCHEC') + ' ' + w, flush=True)
    if not c: FAIL.append(w)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def handle(self):
        try: super().handle()
        except (ConnectionResetError, BrokenPipeError): pass

COUNT = "async ms => { const d = MapView.draw; let n = 0; MapView.draw = function () { n++; return d.call(MapView); }; await new Promise(r => setTimeout(r, ms)); MapView.draw = d; return n; }"

async def main():
    os.makedirs(SHOTS, exist_ok=True)
    A = os.path.join(DIST, 'assets'); files = os.listdir(A)
    ok(not [f for f in files if f.startswith(('hd', 'anim', 'fx')) and f.endswith('.png')], 'plus aucune grande planche PNG dans le jeu livré')
    first = sum(os.path.getsize(os.path.join(A, f)) for f in ('hd.webp', 'hd2.webp', 'fx.webp', 'title.jpg', 'weapons.png')) + os.path.getsize(os.path.join(DIST, 'index.html'))
    ok(first < 16e6, 'moins de 16 Mo avant l\'écran titre (%.1f)' % (first / 1e6))
    ok(len(os.listdir(os.path.join(A, 'battle'))) == 12, 'douze paysages de bataille')
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=DIST)); threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
    async with async_playwright() as p:
        b = await p.chromium.launch(); ctx = await b.new_context(viewport={'width': 1400, 'height': 860}, locale='fr-FR')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://127.0.0.1:%d/index.html' % port); await pg.wait_for_function("typeof Sprites !== 'undefined' && Sprites.ready", timeout=60000)
        ok(await pg.evaluate("Update.verify ? Update.verify().then(r => !r || !r.length || JSON.stringify(r)) : true") in (True, '[]', '{}'), 'le contrôle des fichiers reconnaît les images WebP')
        await pg.evaluate("""() => { UI.closeAll(); document.querySelector('.title-screen') && document.querySelector('.title-screen').remove(); Sfx.play = () => {}; Music.jingle = () => true;
          const g = Game.newGame({ seed: 5, opponents: 3, crisis: 'off', finale: 'off', human: { name: 'X', portrait: 3, books: { sorcery: 6, chaos: 5 }, retorts: [], race: 'highmen' } }); App.start(g); App.me().mana = 3000; }""")
        await pg.wait_for_timeout(7000); await pg.evaluate("UI.closeAll()"); await pg.wait_for_timeout(400)
        await pg.mouse.move(700, 5)

        # ---------- cadence ----------
        n = await pg.evaluate(COUNT, 1500); ok(8 <= n <= 30, 'au repos, une quinzaine d\'images par seconde (%d en 1,5 s)' % n)
        n = await pg.evaluate("async () => { const iv = setInterval(() => { MapView.camX += .02; MapView.clampCam(); }, 8); const r = await (" + COUNT + ")(1000); clearInterval(iv); return r; }"); ok(n >= 20, 'la carte qui défile se redessine à chaque image (%d en 1 s)' % n)
        n = await pg.evaluate("async () => { Panels.menu(); await new Promise(r => setTimeout(r, 300)); const r = await (" + COUNT + ")(1500); UI.closeAll(); return r; }"); ok(n <= 9, 'derrière une fenêtre, quatre images par seconde (%d en 1,5 s)' % n)
        r = await pg.evaluate("""() => { let n = 0; const o = MapView.paintBase; MapView.paintBase = function () { n++; return o.apply(MapView, arguments); }; const out = []; const g = App.game, w = g.world, p = MapView.plane, me = App.me();
          const step = (name, f) => { n = 0; f(); MapView.draw(); out.push([name, n]); }; MapView.draw();
          const c = g.cities[me.fortress], i = c.y * w.w + World.wx(w, c.x + 1); MapView.centerOn(c.x, c.y, c.plane); MapView.draw();
          step('rien', () => {}); step('petit pas', () => { MapView.camX += .8; MapView.clampCam(); }); step('unité', () => { Units.create(g, 'HighMenSwordsmen', me.id, p, c.x, c.y); });
          step('propriétaire', () => { w.planes[p].owner[i] = w.planes[p].owner[i] === 1 ? 2 : 1; }); step('route', () => { w.planes[p].road[i] = w.planes[p].road[i] ? 0 : 1; }); step('corruption', () => { w.planes[p].corrupt[i] = 1; }); step('purification', () => { w.planes[p].corrupt[i] = 0; });
          step('zoom', () => { MapView.ts = 60; }); step('loin', () => { MapView.camX += 12; MapView.clampCam(); }); MapView.paintBase = o; MapView.ts = 72; return Object.fromEntries(out); }""")
        ok(r['rien'] == 0 and r['petit pas'] == 0 and r['unité'] == 0, 'le fond peint resert tant que rien n\'y change (%s)' % r)
        ok(all(r[k] == 1 for k in ('propriétaire', 'route', 'corruption', 'purification', 'zoom', 'loin')), 'et se refait quand un territoire, une route, le sol, le zoom ou la vue change')

        # ---------- brouillard ----------
        r = await pg.evaluate("""() => { const c = App.game.cities[App.me().fortress], w = App.game.world, ex = App.me().explored[c.plane]; MapView.centerOn(c.x, c.y, c.plane); MapView.invalidateVis(); MapView.draw(); const s = MapView._fog.sig;
          MapView.draw(); const same = MapView._fog.sig === s; let j = -1; for (let i = 0; i < ex.length; i++) { const x = i % w.w, y = i / w.w | 0; if (!ex[i] && Math.abs(World.dxw(w, c.x, x)) < 9 && Math.abs(y - c.y) < 5) { j = i; break; } } if (j >= 0) ex[j] = 1; MapView.draw(); return [same, j < 0 || MapView._fog.sig !== s]; }""")
        ok(r == [True, True], 'le brouillard se refait quand une case se découvre, pas avant')

        # ---------- blasons, rivaux inconnus ----------
        r = await pg.evaluate("""() => { const g = App.game, me = App.me(), o = g.players.find(p => p.id !== me.id && !Players.knows(g, me.id, p.id)); if (!o) return null;
          const c1 = MapView.colorOf(o.id); MapView.shield(MapView.ctx, o.id, -99, -99, 20); const k1 = [...MapView._shields.keys()].some(k => k.startsWith('?')); const real = o.color; return [c1, k1, real, MapView.colorOf(me.id) === me.color]; }""")
        ok(r and r[0] == '#9a958a' and r[1] and r[3], 'un rival jamais rencontré : territoire gris, écu gris au point d\'interrogation')
        ok(await pg.evaluate("Array.from({ length: 15 }, (_, i) => Sprites.hasHD('emblem:' + i)).every(Boolean)"), 'les quatorze emblèmes, et celui des cités sans maître')
        r = await pg.evaluate("""() => { const g = App.game, me = App.me(); for (const p of [0, 1]) me.explored[p].fill(1); for (const o of g.players) if (o.id !== me.id) Game.contact(g, me.id, o.id); MapView.invalidateVis(); const c = g.cities[me.fortress]; MapView.centerOn(c.x, c.y, c.plane);
          MapView.ts = 28; MapView.clampCam(); let txt = []; const f = MapView.ctx.fillText; MapView.ctx.fillText = function (t) { txt.push(String(t)); return f.apply(this, arguments); }; MapView.draw(); delete MapView.ctx.fillText; return [MapView._far.length, MapView._far.some(e => txt.includes(e.c.name))]; }""")
        await pg.wait_for_timeout(300); await pg.screenshot(path=os.path.join(SHOTS, '03176-loin.png'))
        ok(r[0] >= 1 and r[1], 'vue de loin : écus et noms des cités (%d à l\'écran)' % r[0])
        await pg.evaluate("() => { MapView.plane = 1; const c = Object.values(App.game.cities).find(c => c.plane === 1); MapView.centerOn(c.x, c.y, 1); App.refresh(); }"); await pg.wait_for_timeout(900); await pg.screenshot(path=os.path.join(SHOTS, '03176-miroir.png'))
        ok(await pg.evaluate("MapView._rims && MapView._rims.size > 0"), 'sur le Miroir, cités et repaires ont leur liseré clair')

        # ---------- eau ----------
        r = await pg.evaluate("""() => { MapView.plane = 0; MapView.ts = 72; const w = App.game.world; let at = null; for (let y = 3; y < w.h - 3 && !at; y++) for (let x = 0; x < w.w; x++) if ([-2, -1, 0, 1, 2].every(d => World.isWaterAt(w, 0, x + d, y) && World.isWaterAt(w, 0, x, y + (Math.abs(d) < 2 ? d : 0)))) { at = [x, y]; break; }
          MapView.centerOn(at[0], at[1], 0); App.setPref('water', true); const o = performance.now; const shot = t => { performance.now = () => t; try { MapView.draw(); } finally { performance.now = o; } const d = MapView.dpr; return MapView.ctx.getImageData(innerWidth / 2 * d, innerHeight / 2 * d, 60, 40).data.join(','); };
          const a = shot(1e6), b = shot(1e6 + 1500), wet = MapView._base.wet; App.setPref('water', false); const c = shot(1e6), d = shot(1e6 + 1500); App.setPref('water', true); return [wet, a !== b, c === d]; }""")
        ok(r == [True, True, True], 'l\'eau bouge, et « Eau animée » la fige (%s)' % r)
        txt = await pg.evaluate("() => { Panels.menu(); const t = [...document.querySelectorAll('.modal')].map(m => m.innerText).join(' '); UI.closeAll(); return t; }"); ok('Eau animée' in txt, 'le menu propose « Eau animée »')

        # ---------- le tour des rivaux ----------
        await pg.evaluate("() => { const g = App.game, c = g.cities[App.me().fortress]; MapView.plane = c.plane; MapView.centerOn(c.x, c.y, c.plane); for (const u of Object.values(g.units)) if (u.owner === App.pid) u.status = 'sentry'; App.refresh(); }")
        r = await pg.evaluate("""async () => { const g = App.game, t0 = g.turn; const tt = AI.takeTurn; let sel = 'x', cam = null, seen = null, br = 0;
          AI.takeTurn = async function (game, pl) { for (let k = 0; k < 6; k++) { const until = performance.now() + 30; while (performance.now() < until); const b = Turn.breathe(); if (b) { br++; await b; } } return tt.call(AI, game, pl); };
          const probe = setTimeout(() => { seen = { live: App.live, busy: UI.busy, cls: document.body.classList.contains('rivals'), pe: getComputedStyle(document.querySelector('#busy')).pointerEvents, end: getComputedStyle(document.querySelector('#side')).pointerEvents };
            const x0 = MapView.camX, cv = document.querySelector('#map'), ev = (n, x, y) => (n === 'mousedown' ? cv : window).dispatchEvent(new MouseEvent(n, { clientX: x, clientY: y, bubbles: true, button: 0 })); ev('mousedown', 700, 400); ev('mousemove', 560, 400); ev('mouseup', 560, 400); cam = MapView.camX !== x0;
            const ts = MapView.ts; cv.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, clientX: 700, clientY: 400, bubbles: true, cancelable: true })); seen.zoom = MapView.ts !== ts; }, 120);
          const auto = setInterval(() => { const b = document.querySelector('#modal-root button.primary') || document.querySelector('#modal-root footer button'); if (b) b.click(); else if ((UI.modals || []).length) UI.closeAll(); }, 120); await App.endTurn(true); clearInterval(auto); AI.takeTurn = tt; clearTimeout(probe); return { seen, cam, br, turn: g.turn - t0, after: [App.live, document.body.classList.contains('rivals'), Game.hooks.breathe] }; }""")
        ok(r['seen'] and r['seen']['live'] and r['seen']['busy'] and r['seen']['cls'], 'pendant le tour des rivaux, la page répond (%s)' % r['seen'])
        ok(r['seen'] and r['seen']['pe'] == 'none' and r['seen']['end'] == 'none' and r['cam'] and r['seen']['zoom'], 'la carte se défile et se zoome, les ordres attendent')
        ok(r['br'] > 0 and r['turn'] == 1 and r['after'] == [False, False, None], 'et tout revient en ordre au tour suivant (%d pauses)' % r['br'])
        await pg.evaluate("UI.closeAll()"); await pg.wait_for_timeout(500)

        # ---------- bataille ----------
        r = await pg.evaluate("""() => { const g = App.game, w = g.world, out = {}; for (const [n, t] of [['grass', T.GRASS], ['forest', T.FOREST], ['desert', T.DESERT], ['tundra', T.TUNDRA], ['swamp', T.SWAMP], ['rock', T.MOUNTAIN]]) for (const p of [0, 1]) { const o = World.terr; World.terr = () => t; out[n + p] = CombatView.sceneKind(w, p, 0, 0); World.terr = o; } return out; }""")
        ok(r['forest0'] == 'forest' and r['rock1'] == 'rock_m' and r['grass1'] == 'grass_m', 'un paysage par terrain et par plan')
        await pg.evaluate("""() => { UI.closeAll(); const g = App.game, pl = App.me(), w = g.world, foe = g.players[1], fc = g.cities[pl.fortress]; pl.diplo[foe.id] = 'war'; foe.diplo[pl.id] = 'war';
          let at = null; for (let d = 2; d < 14 && !at; d++) for (let dx = -d; dx <= d && !at; dx++) for (const dy of [-d, d]) { const x = World.wx(w, fc.x + dx), y = fc.y + dy; const free = (x, y) => World.inY(w, y) && !World.isWaterAt(w, fc.plane, x, y) && !Cities.at(g, fc.plane, x, y) && !Units.at(g, fc.plane, x, y).length && World.get(w, fc.plane, 'site', x, y) < 0; if (!free(x, y)) continue; const nb = World.neighbors(w, x, y).find(([a, b]) => free(a, b)); if (nb) { at = [x, y, nb[0], nb[1]]; break; } }
          for (const t of ['OrcSwordsmen', 'OrcBowmen']) Units.create(g, t, foe.id, fc.plane, at[0], at[1]); const ids = ['HighMenSwordsmen', 'HighMenBowmen'].map(t => Units.create(g, t, pl.id, fc.plane, at[2], at[3]).id); for (const i of ids) g.units[i].moves = 2;
          Move.revealAllFor(g, pl); MapView.centerOn(at[0], at[1], fc.plane); App.selectTile(fc.plane, at[2], at[3], ids); void App.moveSelected(at[0], at[1]); }""")
        await pg.wait_for_function("CombatView.active", timeout=15000); await pg.wait_for_timeout(1200); await pg.evaluate("UI.closeAll()"); await pg.wait_for_timeout(1500)
        r = await pg.evaluate("() => { let n = 0; const o = CombatView.paintScene; CombatView.paintScene = function () { n++; return o.apply(CombatView, arguments); }; CombatView.draw(); CombatView.draw(); const a = n; CombatView.setFocus({ c: 3, r: 8 }); CombatView.zoom = 1.5; CombatView.layout(); CombatView.draw(); CombatView.paintScene = o; return [!!CombatView.sceneImg(CombatView.scene), a, n]; }")
        ok(r == [True, 0, 1], 'le paysage est chargé, peint une fois, repeint quand la vue bouge (%s)' % r)
        n = await pg.evaluate(COUNT, 700); ok(n == 0, 'la carte ne se dessine plus sous la bataille')
        await pg.evaluate("() => { CombatView.zoom = 1; CombatView.focus = null; CombatView.layout(); }"); await pg.wait_for_timeout(300); await pg.screenshot(path=os.path.join(SHOTS, '03176-bataille.png'))
        ok(not errs, 'aucune erreur dans la page' + (' : ' + errs[0][:200] if errs else ''))
        await b.close()
    srv.shutdown()
    print('%d échec(s)' % len(FAIL)); raise SystemExit(1 if FAIL else 0)
asyncio.run(main())
