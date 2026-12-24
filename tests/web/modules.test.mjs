import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readdirSync } from 'node:fs';
import { DOCS, ilYA, lireDoc } from './dom.mjs';
import { conseil, force, motDuJour, ronds } from '../../docs/js/tendance.js';
import { economie, km, trier } from '../../docs/js/stations.js';
import { phraseGain } from '../../docs/js/fiche.js';
import { monde, terre } from '../../docs/js/carte.js';
import { decider, tenue } from '../../docs/js/quand.js';
import { qr } from '../../docs/js/qr.js';

const x = (b, s, h) => ({ date: '2026-12-31', p_baisse: b, p_stable: s, p_hausse: h, variation_c: 0 });
test('tendance : seuils de JOURNAL.md', () => {
  assert.equal(force(x(.5, .2, .3)), 'net');
  assert.equal(force(x(.477, .185, .339)), 'penche');
  assert.equal(force(x(.4, .24, .36)), 'flou');
  assert.equal(force(x(.3, .45, .25)), 'flou');
  assert.match(conseil(x(.1, .2, .7), 'gazole').titre, /devrait augmenter/);
  assert.match(conseil(x(.1, .2, .7), 'gazole').resume, /trop sûr/);
  assert.match(conseil(x(.477, .185, .339), 'gazole').titre, /pourrait baisser/);
  assert.equal(conseil(x(.1, .2, .7), 'gazole', true).conseil, '');
  assert.equal(motDuJour(x(.4, .24, .36)).mot, 'Incertain');
});
test('quand faire le plein : autonomie et règles de JOURNAL.md', () => {
  assert.deepEqual([tenue(250, 40), tenue(60, 40), tenue(20, 40), tenue(NaN, 40), tenue(250, 0)], [5, 0, 0, null, null]);
  // une semaine, avec des chances et une pente au choix ; decale = 1 : prévision de la veille
  const s = (b, h, pente, decale = 0) => Array.from({ length: 7 }, (_, i) => ({ h: i + 1, date: ilYA(decale - i - 1), variation_c: pente * (i + 1), bas_c: -5, haut_c: 5, p_baisse: b, p_stable: 1 - b - h, p_hausse: h }));
  const hausse = decider(s(.1, .7, .5), 4, 50);
  assert.equal(hausse.choix, 'aujourdhui'); assert.match(hausse.gain, /1,00 € sur 50 litres/); // 4 jours × 0,5 c × 50 L
  const baisse = decider(s(.7, .1, -.5), 30, 40);
  assert.equal(baisse.choix, 'attendre'); assert.match(baisse.gain, /1,40 € sur 40 litres/); // 7 jours au plus
  assert.match(decider(s(.7, .1, -.5, 1), 3, 50).gain, /0,75 €/); // la prévision de la veille part d'aujourd'hui
  assert.equal(decider(s(.45, .2, -.5), 5, 50).choix, 'libre'); // tendance fragile
  assert.equal(decider(s(.7, .1, .5), 5, 50).choix, 'libre'); // chances et prix prévu en désaccord
  assert.match(decider(s(.1, .1, 0), 5, 50).raison, /peu bouger/);
  assert.match(decider(s(.7, .1, -.5), 0, 50).raison, /ne permet pas d'attendre/); // la panne sèche passe avant le prix
});
test('pourcentages : la somme fait toujours 100', () => {
  for (const p of [x(.477, .185, .339), x(1 / 3, 1 / 3, 1 / 3), x(.005, .99, .005), x(0, 1, 0)])
    assert.equal(Object.values(ronds(p)).reduce((a, b) => a + parseInt(b), 0), 100);
});
test('économie : trajet aller-retour déduit', () => {
  const g = economie({ prix: 1.8, km: 10 }, 1.9, 50, 6.5);
  assert.ok(Math.abs(g.plein - 5) < 1e-9 && Math.abs(g.trajet - 2 * 10 * 1.3 * .065 * 1.8) < 1e-9);
  assert.ok(Math.abs(g.net - (g.plein - g.trajet)) < 1e-9);
  assert.equal(economie({ prix: 1.8, km: 1, vieux: true }, 1.9, 50, 6.5), null);
  assert.equal(economie({ prix: 1.8, km: 1 }, null, 50, 6.5), null);
});
test('économie : phrases claires', () => {
  globalThis.document = { createElement: () => ({ append() {} }) };
  const dire = (plein, trajet) => phraseGain({ plein, trajet, net: plein - trajet }, 50)?.textContent;
  assert.match(dire(3, 1), /^Environ 2,00 € d'économie sur 50 L/);
  assert.match(dire(.62, .29), /^Petite économie : 0,33 € sur 50 L/);
  assert.match(dire(.66, 2.12), /^Ne vaut pas un détour : vous gagnez 0,66 € .* coûte 2,12 €/);
  assert.equal(dire(.3, .1), undefined);
});
test('tris : les prix anciens restent en dernier', () => {
  const l = [{ id: 1, prix: 1.7, km: 9 }, { id: 2, prix: 1.75, km: 1 }, { id: 3, prix: 1.5, km: .5, vieux: true }];
  const gain = s => economie(s, 1.8, 50, 6.5), ordre = t => trier(l, t, gain).map(s => s.id).join('');
  assert.deepEqual([ordre('prix'), ordre('distance'), ordre('affaire')], ['123', '213', '123']);
});
test('géographie', () => {
  assert.ok(Math.abs(km({ lon: 2.3522, lat: 48.8566 }, { lon: 4.8357, lat: 45.764 }) - 392) < 3);
  const p = { lon: 2.44, lat: 44.44 }, r = terre(...monde(p, 14), 14);
  assert.ok(Math.abs(r.lon - p.lon) < 1e-9 && Math.abs(r.lat - p.lat) < 1e-9);
});
test('QR code : grilles vérifiées contre un autre encodeur le 2026-12-24', () => {
  const h = t => createHash('sha256').update(qr(t).map(l => l.join('')).join('\n')).digest('hex').slice(0, 16);
  assert.equal(h('https://0x3ce.github.io/carbu-bench/y.html#45.727,4.829'), 'a1e22969e5a2f227');
  assert.equal(h('https://0x3ce.github.io/carbu-bench/y.html#44.4312345,-1.2512345'), '4a25b4f57b0b6754');
});
test('pages : même menu, liens et fichiers présents', () => {
  const pages = ['index.html', 'stations.html', 'previsions.html', 'comprendre.html'], menu = f => lireDoc(f).match(/<header[\s\S]*?<\/header>/)[0].replace(' aria-current="page"', '');
  for (const f of pages) {
    const t = lireDoc(f);
    assert.equal(menu(f), menu(pages[0]), f);
    assert.equal(t.match(/aria-current="page"/g).length, 1, f);
    assert.equal(t.match(/<h1/g).length, 1, f);
    for (const [, u] of t.matchAll(/(?:href|src)="([^"#:]+?)(?:#[^"]*)?"/g)) if (u !== './') lireDoc(u);
  }
  const permis = new Set(['./', ...pages, 'y.html']);
  assert.ok(readdirSync(DOCS).filter(f => f.endsWith('.html')).every(f => permis.has(f)));
});
