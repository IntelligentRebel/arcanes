'use strict';
// v0.31.76 : l'index des unités (mêmes parties, jamais périmé), le tour en morceaux, la mémoire des épreuves tenue à l'essai.
const { loadEngine } = require('./load'); const E = loadEngine(); const { Game, Turn, Units, AI, Cities } = E;
let bad = 0; const t = (c, w) => { console.log((c ? 'OK   ' : 'ÉCHEC') + ' ' + w); if (!c) bad++; };
const mk = seed => { const g = Game.newGame({ seed, mapW: 50, mapH: 34, opponents: 2, difficulty: 'hard', human: { name: 'X', portrait: 0, books: { death: 5, chaos: 5 }, retorts: [], race: 'orc' } }); for (const p of g.players) { p.human = false; p.aiLevel = 'hard'; } return g; };
const sig = g => { const s = JSON.stringify(Object.assign({}, g, { rng: g.rng.s, simId: 0 })); let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h; };
(async () => {
  AI.LAB = false;
  // l'index comparé au balayage à chaque lecture, sur 45 tours
  const errs = [], ce = console.error; console.error = (...a) => errs.push(a.map(x => (x && x.message) || x).join(' '));
  Units.CHECK = true; const a = mk(21); for (let i = 0; i < 45; i++) await Turn.endTurn(a); Units.CHECK = false; console.error = ce;
  t(!errs.some(x => /périmé/.test(x)), 'l\'index des unités dit toujours la même chose que le balayage' + (errs.length ? ' (' + errs[0].slice(0, 120) + ')' : ''));
  // sans index : exactement la même partie
  const ix = Units.indexed; Units.indexed = fn => fn(); const b = mk(21); for (let i = 0; i < 45; i++) await Turn.endTurn(b); Units.indexed = ix;
  t(sig(a) === sig(b), 'avec ou sans index, la même partie');
  // des pauses à chaque point de respiration : la même partie encore
  let n = 0; Game.hooks.breathe = () => { n++; return n % 7 ? null : new Promise(r => setImmediate(r)); };
  const c = mk(21); for (let i = 0; i < 45; i++) await Turn.endTurn(c); Game.hooks.breathe = null;
  t(n > 1000 && sig(a) === sig(c), 'le tour en morceaux donne la même partie (' + n + ' pauses possibles)');
  // hors du tour, une écriture directe se voit tout de suite
  const u = Object.values(a.units)[0], x0 = u.x, y0 = u.y; Units.at(a, u.plane, x0, y0); u.x = (x0 + 1) % 50;
  t(Units.at(a, u.plane, u.x, y0).includes(u) && !Units.at(a, u.plane, x0, y0).includes(u), 'hors du tour des rivaux, un déplacement direct se voit aussitôt');
  t(Units._on === 0, 'l\'index s\'éteint à la fin du tour');
  t(AI.feat({ aiLevel: 'hardcore' }, 'tmemo', 3) && !AI.feat({ aiLevel: 'hard' }, 'tmemo', 3), 'la mémoire des épreuves sert en Hardcore seulement (banc 29)');
  t(!('surcharge' in Game) && !Object.keys(E).includes('Lab'), 'les règles du banc 29 ne sont pas dans le moteur');
  if (bad) { console.log(bad + ' échec(s)'); process.exit(1); } console.log('tout est bon');
})();
