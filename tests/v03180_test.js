'use strict';
// v0.31.80 : un sorcier rival ne mène jamais un peuple étranger à tous ses livres
const { loadEngine } = require('./load'); const E = loadEngine(); const { Game, DATA, U } = E;
let bad = 0; const t = (c, w) => { console.log((c ? 'OK    ' : 'ÉCHEC ') + w); if (!c) bad++; };
const names = l => l.map(r => r.id).sort().join(',');
const V = DATA.wizards.find(w => w.id === 'vorgath');
t(names(Game.racesOf(V, 'arcanus')) === 'gnoll,lizardman,orc', 'Vorgath sur Arcanus : Orques, Gnolls ou Hommes-lézards (' + names(Game.racesOf(V, 'arcanus')) + ')');
t(DATA.wizards.every(w => ['arcanus', 'myrror'].every(p => { const l = Game.racesOf(w, p); return l.length && l.every(r => r.plane === p && Game.raceLean(w, r.id) > 1); })), 'chaque sorcier a au moins un peuple qui va avec ses livres, sur chaque plan');
t(Game.racesOf({ books: {} }, 'arcanus').length === 9, 'sans livre : tous les peuples du plan');
let n = 0, off = [], seen = {};
for (let s = 1; s <= 40; s++) {
  const g = Game.newGame({ seed: s, mapW: 60, mapH: 40, opponents: 3, difficulty: 'normal', human: { name: 'X', portrait: 0, books: { life: 5, nature: 5 }, retorts: ['sageMaster'], race: 'halfling' } });
  for (const p of g.players) { if (p.human) continue; n++; (seen[p.name] = seen[p.name] || new Set()).add(p.race); if (!(Game.raceLean(p, p.race) > 1)) off.push(p.name + ' ' + p.race); if (g.cities[p.fortress].race !== p.race) off.push('capitale ' + p.name); }
}
t(!off.length, n + ' rivaux tirés, aucun peuple étranger à ses livres ' + off.slice(0, 5).join(' ; '));
t(Object.values(seen).filter(x => x.size >= 2).length >= 10, 'les rivaux varient encore d\'une partie à l\'autre (' + Object.entries(seen).map(([k, v]) => k + ' ' + v.size).join(', ') + ')');
if (bad) { console.log(bad + ' échec(s)'); process.exit(1); } console.log('tout est bon');
