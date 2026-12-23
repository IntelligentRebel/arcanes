'use strict';
// v0.31.81 : la promotion des vétérans, une seule règle pour le joueur et pour les rivaux (banc 29)
const { loadEngine } = require('./load'); const E = loadEngine(); E.AI.LAB = false; const { Game, Turn, DATA, Units, Cities, AI } = E;
let bad = 0; const t = (c, w) => { console.log((c ? 'OK    ' : 'ÉCHEC ') + w); if (!c) bad++; };
(async () => {
  t(Object.keys(DATA.races).filter(r => !Game.topCorps(r).length).join() === 'halfling', 'chaque peuple a ses meilleurs corps, sauf les Halfelins');
  t(Game.topCorps('highmen')[0] === 'Paladin' && !Object.keys(DATA.races).some(r => Game.topCorps(r).some(x => DATA.units[x].en === 'Swordsmen' || !Game.isTroop(x))), 'des troupes seulement, la plus forte d\'abord');
  const g = Game.newGame({ seed: 4, mapW: 50, mapH: 34, opponents: 2, difficulty: 'normal', human: { name: 'X', portrait: 0, books: { life: 9 }, retorts: [], race: 'highmen' } });
  const me = g.players[0], c = g.cities[me.fortress], sp = DATA.races.highmen.units.find(x => DATA.units[x].en === 'Spearmen'), sw = DATA.races.highmen.units.find(x => DATA.units[x].en === 'Swordsmen');
  for (const u of Units.at(g, c.plane, c.x, c.y)) Units.remove(g, u);
  c.buildings = { barracks: true }; me.gold = 1000;
  const u = Units.create(g, sp, 0, c.plane, c.x, c.y, { xp: 59 });
  t(!Game.promoteOptions(g, u).length, 'une troupe qui n\'est pas vétérane : rien');
  u.xp = 80; t(!Game.promoteOptions(g, u).length, 'vétérane, mais l\'empire ne sait former aucun meilleur corps : rien');
  // une seconde cité sait former des cavaliers : la caserne d'ici suffit alors
  Cities.create(g, 0, 'highmen', c.plane, (c.x + 8) % 50, c.y, { pop: 5000, buildings: ['barracks', 'smithy', 'stables'] });
  const o = Game.promoteOptions(g, u); t(o.length === 1 && o[0].type === 'HighMenCavalry' && o[0].full && o[0].cost === Math.max(40, 2 * (DATA.units.HighMenCavalry.cost - DATA.units[sp].cost)), 'l\'empire forme des Cavaliers ailleurs : promotion possible ici (' + JSON.stringify(o) + ')');
  t(Game.promotable(g, c).length === 1, 'la cité compte un vétéran à promouvoir');
  u.dmg = 3; u.moves = 2; const gold = me.gold, r = Game.promote(g, u.id, 'HighMenCavalry');
  t(r.ok && u.type === 'HighMenCavalry' && u.xp === 40 && u.dmg === 0 && u.moves === 0 && me.gold === gold - o[0].cost, 'promue : effectif complet, moitié de l\'expérience, plus de mouvement, or payé');
  u.xp = 90; t(!Game.promoteOptions(g, u).length, 'un corps d\'exception ne se promeut pas une seconde fois par la caserne');
  // la cité qui forme elle-même la troupe visée : l'ancienne règle, inchangée
  c.buildings = { barracks: true, smithy: true }; const v = Units.create(g, sp, 0, c.plane, c.x, c.y, { xp: 70 }), k = Game.promoteOptions(g, v).find(x => x.type === sw);
  t(k && !k.full && Game.promote(g, v.id, sw).ok && v.xp === 70, 'la cité forme des Épéistes : grade et expérience conservés');
  const w = Units.create(g, sp, 0, c.plane, c.x, c.y, { xp: 90, undead: true }); t(!Game.promoteOptions(g, w).length, 'un mort-vivant ne se promeut pas');
  delete c.buildings.barracks; const z = Units.create(g, sp, 0, c.plane, c.x, c.y, { xp: 90 }); t(!Game.promoteOptions(g, z).some(x => x.full), 'sans caserne : pas de nouveau corps');
  // le joueur l'apprend une fois
  c.buildings.barracks = true; g.turn = 5; const n0 = g.log.length; Game.startTurnFor(g, me); Game.startTurnFor(g, me);
  t(g.log.slice(n0).filter(e => /meilleur corps/.test(e.text)).length === 1, 'le joueur l\'apprend une seule fois');
  // les rivaux : jamais en Facile, une ville d'armes et des promotions dès Normale
  for (const lvl of ['easy', 'normal', 'hard']) {
    const h = Game.newGame({ seed: 8, mapW: 60, mapH: 40, opponents: 3, difficulty: lvl, crisis: 'off', finale: 'off', human: { name: 'X', portrait: 0, books: { death: 5, chaos: 5 }, retorts: [], race: 'orc' } }); for (const p of h.players) { p.human = false; p.aiLevel = lvl; }
    let n = 0; const p0 = Game.promote; Game.promote = function () { const q = p0.apply(Game, arguments); if (q.ok) n++; return q; }; for (let i = 0; i < 110; i++) await Turn.endTurn(h); Game.promote = p0;
    const so = Object.values(h.units).filter(x => x.owner >= 0 && !x.hero && !x.summoned && Game.isTroop(x.type)), el = so.filter(x => Game.topCorps(DATA.units[x.type].race).includes(x.type)).length, pc = Math.round(100 * el / so.length);
    t(lvl === 'easy' ? n === 0 : n >= 5 && pc >= 10, lvl + ' : ' + n + ' promotions en 110 tours, ' + pc + ' % des troupes levées sont des meilleurs corps');
    t(!h.log.some(e => / promus : /.test(e.text)), lvl + ' : les promotions des rivaux n\'encombrent pas le journal');
  }
  if (bad) { console.log(bad + ' échec(s)'); process.exit(1); } console.log('tout est bon');
})();
