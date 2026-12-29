'use strict';
// (0.31.81) la règle promo et la ville d'armes sont entrées dans le jeu (Game.promoteOptions, AI.promoteVeterans, AI.armsBuild) : ne plus rejouer les règles promo et arms sur un moteur récent ; les relevés (census, stats) servent toujours
// Banc 29 : des règles à l'essai, posées sur le moteur par le banc seulement. Le jeu ne contient rien de tout cela.
//   cap    : au-delà de 6 troupes, plus 2 par cité, chaque troupe de plus coûte 1 or par tour, puis 2 (de petites armées)
//   promo  : dans une cité à soi qui a une caserne, une troupe vétérane devient, contre de l'or, une troupe d'élite de son peuple ;
//            il faut savoir former cette élite quelque part dans l'empire
//   arms   : l'IA fait d'une de ses cités une ville d'armes, qui bâtit d'abord de quoi former l'élite (sans rien changer aux règles)
// rules : posées pour tous les sorciers (cap, promo) ; arms, lui, peut ne valoir que pour le sorcier observé (aiExp.arms)
const Lab = {
  rules: {}, seen: null, noMil: false,
  soldier(E, u) { const d = E.DATA.units[u.type]; return !!d && u.owner >= 0 && !u.hero && !u.summoned && d.race !== 'fantastic' && !d.sailing && !d.abilities.createOutpost && !d.abilities.construction && !d.abilities.scout; },
  soldiers(E, game, pid) { return Object.values(game.units).filter(u => u.owner === pid && Lab.soldier(E, u)); },
  room(E, game, pid) { return 6 + 2 * E.Cities.ofPlayer(game, pid).length; },
  surcharge(E, game, pid) { const K = Lab.room(E, game, pid), x = Lab.soldiers(E, game, pid).length - K; return x <= 0 ? 0 : x + Math.max(0, x - Math.ceil(K / 2)); },
  arms(pl) { return !!(Lab.rules.promo || Lab.rules.arms || (pl && pl.aiExp && pl.aiExp.arms)); },
  fresh(E, t, owner) { return E.Units.strength(Lab.game, { type: t, ench: [], xp: 0, weapon: 0, owner, dmg: 0 }); },
  // les troupes d'élite d'un peuple : bien plus fortes que ses épéistes (ou ses lanciers), à pied, à cheval ou à distance
  elites(E, race, owner) {
    if (E.Game.topCorps) return E.Game.topCorps(race);
    const key = race; Lab._el = Lab._el || {}; if (Lab._el[key]) return Lab._el[key];
    const ok = t => { const d = E.DATA.units[t]; return d && !d.sailing && !d.abilities.createOutpost && !d.abilities.construction && !d.abilities.scout && !d.abilities.siegeOnly && t !== 'Catapult' && (d.melee >= 2 || d.ranged >= 2); };
    const l = (E.DATA.races[race] ? E.DATA.races[race].units : []).filter(ok), sw = l.find(t => E.DATA.units[t].en === 'Swordsmen') || l[0]; if (!sw) return Lab._el[key] = [];
    const s0 = Lab.fresh(E, sw, owner);
    return Lab._el[key] = l.filter(t => Lab.fresh(E, t, owner) >= 1.5 * s0).sort((a, b) => Lab.fresh(E, b, owner) - Lab.fresh(E, a, owner));
  },
  isElite(E, u) { const d = E.DATA.units[u.type]; return Lab.soldier(E, u) && Lab.elites(E, d.race, u.owner).includes(u.type); },
  // ce qui manque à une cité pour former t (les bâtiments préalables compris), dans l'ordre où elle peut les bâtir
  missing(E, game, c, t) {
    const out = [], add = b => { if (c.buildings[b] || out.includes(b)) return true; const d = E.DATA.buildings[b]; if (!d) return false; for (const q of d.requires || d.req || []) if (!add(q)) return false; out.push(b); return true; };
    for (const b of E.DATA.units[t].requires || E.DATA.units[t].req || []) if (!add(b)) return null;
    return out;
  },
  armsCity(E, game, pl) {
    const cs = E.Cities.ofPlayer(game, pl.id).filter(c => Lab.elites(E, c.race, pl.id).length); if (!cs.length) return null;
    const cur = pl._armsCity != null && cs.find(c => c.id === pl._armsCity); if (cur) return cur;
    const best = E.U.max(cs, c => E.Cities.econ(game, c).prod + (c.fortress ? 5 : 0)); pl._armsCity = best.id; return best;
  },
  // l'IA et ses vétérans : elle promeut, deux par tour au plus, en gardant 150 d'or
  promote(E, game, pl) {
    const cs = E.Cities.ofPlayer(game, pl.id), by = {}; for (const c of cs) for (const t of E.Cities.buildableUnits(game, c)) if (Lab.elites(E, c.race, pl.id).includes(t)) (by[c.race] = by[c.race] || new Set()).add(t);
    let n = 0;
    for (const c of cs) {
      if (n >= 2 || !c.buildings.barracks) continue;
      for (const u of E.Units.at(game, c.plane, c.x, c.y)) {
        if (n >= 2 || u.owner !== pl.id || !Lab.soldier(E, u) || Lab.isElite(E, u) || u.xp < 60) continue;
        const race = E.DATA.units[u.type].race, set = by[race]; if (!set) continue;
        const far = E.DATA.units[u.type].ranged > 0, pool = [...set].filter(t => (E.DATA.units[t].ranged > 0) === far), t = E.U.max(pool.length ? pool : [...set], x => Lab.fresh(E, x, pl.id)); if (!t) continue;
        const gold = Math.max(40, 2 * (E.DATA.units[t].cost - E.DATA.units[u.type].cost)); if (pl.gold < gold + 150) continue;
        pl.gold -= gold; u.type = t; u.xp = Math.floor(u.xp / 2); u.dmg = 0; u.moves = 0; n++; Lab.stats.promos++;
      }
    }
  },
  // l'IA et ses effectifs : au-dessus du plafond, elle congédie ses recrues de trop, deux par tour, dans les cités sans danger
  trim(E, game, pl) {
    let over = Lab.soldiers(E, game, pl.id).length - Lab.room(E, game, pl.id); if (over <= 0) return;
    let n = 0;
    for (const c of E.Cities.ofPlayer(game, pl.id)) {
      if (n >= 2 || over <= 0) return; if (E.AI.threatNear(game, pl, c) > 0) continue;
      const g = E.Units.at(game, c.plane, c.x, c.y).filter(u => u.owner === pl.id && Lab.soldier(E, u)), extra = g.length - E.AI.garrisonWant(game, c, 0); if (extra <= 0) continue;
      const w = g.filter(u => u.xp < 60 && !Lab.isElite(E, u)).sort((a, b) => E.Units.strength(game, a) - E.Units.strength(game, b))[0]; if (!w) continue;
      E.Game.disband(game, w.id); n++; over--; Lab.stats.sacked++;
    }
  },
  install(E) {
    if (E._lab29) return; E._lab29 = true;
    // (banc 30) la promotion est dans le jeu : on compte celles du sorcier observé et celles des autres
    if (E.Game.topCorps) { const pr = E.Game.promote; E.Game.promote = function (game, uid) { const u = game.units[uid], o = u ? u.owner : -1, r = pr.apply(E.Game, arguments); if (r && r.ok) { Lab.stats.promos++; if (o === 0) Lab.stats.promos0++; } return r; }; }
    const gpt = E.Players.goldPerTurn; E.Players.goldPerTurn = function (game, pl) { const r = gpt.call(E.Players, game, pl); if (Lab.rules.cap) r.gold -= Lab.surcharge(E, game, pl.id); return r; };
    const bu = E.Cities.buildableUnits; E.Cities.buildableUnits = function (game, c) { const l = bu.apply(E.Cities, arguments); return Lab.noMil ? l.filter(t => !E.AI.isMilitary(t)) : l; };
    // (petites armées) entre deux troupes, la plus forte pèse davantage : une place se paie autant pour l'une que pour l'autre
    const uv = E.AI.unitValue; E.AI.unitValue = function (game, c, t) { const v = uv.apply(E.AI, arguments); if (!Lab.rules.cap) return v; Lab.game = game; return v * Math.pow(Math.max(1, Lab.fresh(E, t, c.owner)), .45); };
    const cp = E.AI.chooseProduction; E.AI.chooseProduction = function (game, c) {
      const pl = game.players[c.owner]; if (!pl) return cp.call(E.AI, game, c); Lab.game = game;
      const calm = (Lab.rules.cap || Lab.arms(pl)) && E.AI.threatNear(game, pl, c) <= 0;
      const held = calm && E.Units.at(game, c.plane, c.x, c.y).filter(u => u.owner === c.owner && Lab.soldier(E, u)).length >= 1;
      if (held && game.turn >= 40 && Lab.arms(pl) && Lab.armsCity(E, game, pl) === c) {
        // le chantier le plus court vers une troupe d'élite de ce peuple
        let best = null; for (const t of Lab.elites(E, c.race, pl.id)) { const m = Lab.missing(E, game, c, t); if (!m || m.some(b => (E.DATA.races[c.race].cannotBuild || []).includes(b))) continue; const cost = E.U.sum(m, b => E.DATA.buildings[b].cost); if (!best || cost < best.cost) best = { m, cost }; }
        if (best && best.m.length) { const b = best.m.find(x => E.Cities.canBuild(game, c, x)); if (b) return { type: 'building', id: b }; }
      }
      if (Lab.rules.cap && held && Lab.soldiers(E, game, pl.id).length >= Lab.room(E, game, pl.id)) { Lab.noMil = true; try { return cp.call(E.AI, game, c); } finally { Lab.noMil = false; } }
      return cp.call(E.AI, game, c);
    };
    const tt = E.AI.takeTurn; E.AI.takeTurn = async function (game, pl) { Lab.game = game; if (pl.alive && Lab.rules.promo) Lab.promote(E, game, pl); if (pl.alive && Lab.rules.cap) Lab.trim(E, game, pl); return tt.call(E.AI, game, pl); };
    // (banc 31) les sorts inédits vraiment lancés (hors batailles simulées) : ceux du sorcier observé, ceux des autres ; les cités prises entre sorciers
    const SP = E.Spells || (typeof Spells !== 'undefined' ? Spells : null), CS = E.CombatSpells || (typeof CombatSpells !== 'undefined' ? CombatSpells : null);
    const novel = id => !!(E.DATA.spells[id] && E.DATA.spells[id].novel && !E.DATA.spells[id].legend), note = (id, pid) => { Lab.stats[pid === 0 ? 'inObs' : 'inRiv']++; Lab.stats.by[id] = (Lab.stats.by[id] || 0) + 1; };
    if (SP) { const ap = SP.apply; SP.apply = function (game, pl, id) { const r = ap.apply(SP, arguments); if (novel(id) && !(r && r.ok === false)) note(id, pl.id); return r; }; }
    if (CS) { const cc = CS.cast; CS.cast = function (bt, side, id) { const pl = novel(id) && !bt.sim ? bt.player(side) : null, r = cc.apply(CS, arguments); if (pl && r !== false) note(id, pl.id); return r; }; }
    const cap = E.Game.captureCity; E.Game.captureCity = async function (game, city, pid) { if (city && city.owner >= 0 && pid >= 0 && city.owner !== pid) Lab.stats.prises++; return cap.apply(E.Game, arguments); };
    // les batailles entre sorciers : combien, et combien de troupes y prennent part
    const at = E.Game.attack; E.Game.attack = async function (game, ids) { const a = (ids || []).length, t = Date.now(); Lab.stats.fights++; Lab.stats.men += a; return at.apply(E.Game, arguments); };
  },
  start(E, job) { Lab.rules = job.rules || {}; Lab.noMil = false; Lab._el = null; Lab.stats = { promos: 0, promos0: 0, sacked: 0, fights: 0, men: 0, lead: 0, inObs: 0, inRiv: 0, prises: 0, by: {} }; Lab.leader = null; if (job.rules || (job.exp && job.exp.arms) || job.lab) Lab.install(E); },
  // l'état des troupes de tous les sorciers en vie : effectif par sorcier, part des troupes de base, d'élite et des invocations
  census(E, game) {
    Lab.game = game; const al = game.players.filter(p => p.alive), us = Object.values(game.units).filter(u => u.owner >= 0 && !u.hero), so = us.filter(u => Lab.soldier(E, u)), el = so.filter(u => Lab.isElite(E, u)), vet = so.filter(u => u.xp >= 60);
    const pc = f => { const a = so.filter(f); return a.length ? +(100 * a.filter(u => Lab.isElite(E, u)).length / a.length).toFixed(1) : null; };
    let pairs = 0, war = 0, pact = 0; for (const p of al) for (const q of al) if (q.id > p.id) { const st = p.diplo[q.id] || 'none'; pairs++; if (st === 'war') war++; else if (st !== 'none') pact++; }
    return { guerres: pairs ? Math.round(100 * war / pairs) : null, pactes: pairs ? Math.round(100 * pact / pairs) : null, eliteObs: pc(u => u.owner === 0), eliteRiv: pc(u => u.owner > 0), par: +(us.length / Math.max(1, al.length)).toFixed(1), troupes: +(so.length / Math.max(1, al.length)).toFixed(1), elite: so.length ? +(100 * el.length / so.length).toFixed(1) : 0, veterans: so.length ? +(100 * vet.length / so.length).toFixed(1) : 0,
      invoc: us.length ? +(100 * us.filter(u => u.summoned).length / us.length).toFixed(1) : 0, vivants: al.length };
  },
};
if (typeof module !== 'undefined') module.exports = Lab;
