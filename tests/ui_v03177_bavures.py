"""v0.31.77 : un sprite n'est jamais redimensionné depuis une planche partagée (les cases s'y touchent : une carte graphique qui réduit
l'image prenait un peu de la voisine, d'où des traits de couleur sur la carte). Chaque sprite est d'abord découpé à sa taille."""
import asyncio, os, http.server, threading, functools
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DIST = os.path.join(ROOT, 'dist', 'arcanes'); FAIL = []
GPU = ['--use-angle=swiftshader', '--use-gl=angle', '--enable-gpu-rasterization', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--enable-accelerated-2d-canvas']
def ok(c, w):
    print(('OK   ' if c else 'ÉCHEC') + ' ' + w, flush=True)
    if not c: FAIL.append(w)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def handle(self):
        try: super().handle()
        except (ConnectionResetError, BrokenPipeError): pass
SPY = """() => { const P = CanvasRenderingContext2D.prototype, o = P.drawImage; window.BAD = {}; window.SEEN = 0;
  P.drawImage = function (s, ...a) { if ([Sprites.hd, Fx.img, Weapons.img, PortraitAnim.img, ...(Anim.img || [])].includes(s)) { SEEN++; const t = this.getTransform();
      const plain = a.length === 8 && a[2] === a[6] && a[3] === a[7] && Number.isInteger(a[4]) && Number.isInteger(a[5]) && t.isIdentity;
      if (!plain) { const w = (new Error().stack.split('\\n')[2] || '').trim().slice(0, 80); BAD[w] = (BAD[w] || 0) + 1; } } return o.call(this, s, ...a); }; }"""
async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=DIST)); threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=GPU); pg = await (await b.new_context(viewport={'width': 1200, 'height': 760}, locale='fr-FR')).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://127.0.0.1:%d/index.html' % port); await pg.wait_for_function("typeof Sprites !== 'undefined' && Sprites.ready", timeout=90000)
        # la bavure elle-même, sur une carte graphique (simulée) : chaque sprite réduit comparé au même sprite seul dans son image
        r = await pg.evaluate("""() => { const J = JSON.parse(JSON.stringify(window.HD_JSON)), px = (c) => c.getContext('2d').getImageData(0, 0, 90, 90).data; let bad = [], n = 0;
          for (const k of Object.keys(J).filter((k, i) => i % 6 === 0 && Array.isArray(J[k]))) { const R = J[k].slice(0, 4), was = Sprites.hdMap[k][4];
            const alone = document.createElement('canvas'); alone.width = R[2]; alone.height = R[3]; alone.getContext('2d').drawImage(was ? Sprites.virt[k] : Sprites.hd, was ? 0 : R[0], was ? 0 : R[1], R[2], R[3], 0, 0, R[2], R[3]);
            const mk = f => { const c = document.createElement('canvas'); c.width = c.height = 90; const x = c.getContext('2d'); x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; f(x); return px(c); };
            const a = mk(x => Sprites.draw(x, k, 10.3, 10.6, 61, 61)), e = mk(x => x.drawImage(alone, 10.3, 10.6, 61, 61)); let d = 0; for (let i = 0; i < a.length; i++) d = Math.max(d, Math.abs(a[i] - e[i])); n++; if (d > 8 && !/^c(wall|house):/.test(k)) bad.push(k + ' ' + d); } return [n, bad.slice(0, 5), bad.length]; }""")
        ok(r[0] > 40 and r[2] == 0, 'aucun sprite ne prend de couleur à son voisin (%d comparés, %d en défaut %s)' % (r[0], r[2], r[1]))
        await pg.evaluate(SPY)
        await pg.evaluate("""() => { UI.closeAll(); document.querySelector('.title-screen') && document.querySelector('.title-screen').remove(); Sfx.play = () => {}; Music.jingle = () => true;
          App.start(Game.newGame({ seed: 5, opponents: 2, crisis: 'off', finale: 'off', human: { name: 'X', portrait: 0, books: { chaos: 6, sorcery: 5 }, retorts: [], race: 'highmen' } })); App.me().mana = 9000; }""")
        await pg.wait_for_function("Anim.img", timeout=60000); await pg.wait_for_function("UI.modals.length > 0", timeout=15000); await pg.evaluate("UI.closeAll()")
        for pl in (0, 1):
            for ts in (100, 72, 30):
                await pg.evaluate("([p, ts]) => { const g = App.game, me = App.me(); me.explored[p].fill(1); const w = g.world.planes[p]; for (let i = 0; i < w.corrupt.length; i += 9) w.corrupt[i] = 1; const c = Object.values(g.cities).find(c => c.plane === p); MapView.plane = p; MapView.ts = ts; MapView.centerOn(c.x, c.y, p); for (const u of Object.values(g.units).slice(0, 6)) u.weapon = 2; App.refresh(); }", [pl, ts]); await pg.wait_for_timeout(700)
        await pg.evaluate("""() => { const g = App.game, pl = App.me(), w = g.world, foe = g.players[1], fc = g.cities[pl.fortress]; pl.diplo[foe.id] = 'war'; foe.diplo[pl.id] = 'war'; UI.closeAll();
          let at = null; for (let d = 2; d < 14 && !at; d++) for (let dx = -d; dx <= d && !at; dx++) for (const dy of [-d, d]) { const x = World.wx(w, fc.x + dx), y = fc.y + dy; const free = (x, y) => World.inY(w, y) && !World.isWaterAt(w, fc.plane, x, y) && !Cities.at(g, fc.plane, x, y) && !Units.at(g, fc.plane, x, y).length && World.get(w, fc.plane, 'site', x, y) < 0; if (!free(x, y)) continue; const nb = World.neighbors(w, x, y).find(([a, b]) => free(a, b)); if (nb) { at = [x, y, nb[0], nb[1]]; break; } }
          for (const t of ['OrcSwordsmen', 'OrcBowmen', 'HellHounds']) Units.create(g, t, foe.id, fc.plane, at[0], at[1]); const ids = ['HighMenSwordsmen', 'HighMenBowmen', 'HighMenMagician'].map(t => { const u = Units.create(g, t, pl.id, fc.plane, at[2], at[3]); u.weapon = 2; u.moves = 2; return u.id; });
          Move.revealAllFor(g, pl); App.selectTile(fc.plane, at[2], at[3], ids); void App.moveSelected(at[0], at[1]); }""")
        await pg.wait_for_function("CombatView.active", timeout=15000); await pg.wait_for_timeout(1500); await pg.evaluate("UI.closeAll()"); await pg.evaluate("() => { const b = [...document.querySelectorAll('button')].find(b => /Automatiser toute/.test(b.textContent)); if (b) b.click(); }"); await pg.wait_for_timeout(9000)
        r = await pg.evaluate("[SEEN, BAD]"); ok(r[0] > 20 and not r[1], 'carte, zooms, Miroir, corruption, armes magiques, bataille : aucune image redimensionnée depuis une planche (%d découpes, %s)' % (r[0], r[1]))
        ok(await pg.evaluate("Anim._cells && Anim._cells.px < 17e6"), 'les images d\'animation découpées restent sous 64 Mo')
        ok(not errs, 'aucune erreur dans la page' + (' : ' + errs[0][:200] if errs else ''))
        await b.close()
    srv.shutdown(); print('%d échec(s)' % len(FAIL)); raise SystemExit(1 if FAIL else 0)
asyncio.run(main())
