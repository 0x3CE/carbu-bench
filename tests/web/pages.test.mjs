import test from 'node:test';
import assert from 'node:assert/strict';
import { calme, donnees, ilYA, lireDoc, ouvrir } from './dom.mjs';

const prevision = d => u => u.includes('donnees.json') ? d : undefined;
const station = (id, k, prix, age, lon, plus = {}) => ({ id, adresse: 'RUE ' + id, ville: 'Valady', cp: '12330', geom: { lon, lat: 44.45 }, [k + '_prix']: prix, [k + '_maj']: ilYA(age) + 'T06:45:42+00:00', [k + '_rupture_type']: null, horaires_automate_24_24: 'Non', services_service: [], ...plus });
const position = { geolocation: { getCurrentPosition: ok => ok({ coords: { longitude: 2.430123, latitude: 44.450456 } }) } };
/** Service de stations simulé : lots par carburant, et journal des adresses appelées. */
const service = (lots, vus = []) => u => {
  const d = decodeURIComponent(u).replaceAll('+', ' ');
  vus.push(d);
  if (d.includes('geo.api')) return d.includes('=Clairv') ? [{ nom: "Clairvaux-d'Aveyron", codesPostaux: ['12330'], departement: { nom: 'Aveyron' }, centre: { coordinates: [2.41, 44.43] } }] : [];
  if (d.includes('geocodage')) return { features: d.includes('Nuces') ? [{ geometry: { coordinates: [2.4403, 44.4408] }, properties: { name: 'Place de Nuces', type: 'street', city: 'Valady', postcode: '12330' } }] : [] };
  const k = d.match(/order_by=(\w+)_prix/)[1], i = Number(d.match(/offset=(\d+)/)[1]), l = lots[k] ?? [];
  return { total_count: l.length, results: l.slice(i, i + 100) };
};
function verifierGraphe(svg, largeur) {
  const n = svg.tous();
  assert.ok(n.length > 10);
  for (const e of n) {
    for (const v of Object.values(e.attrs)) assert.doesNotMatch(v, /NaN|undefined|Infinity/);
    for (const [, x, y] of (e.attrs.d ?? '').matchAll(/[ML]([-\d.]+) ([-\d.]+)/g)) assert.ok(x >= 0 && x <= largeur && y >= 0 && y <= 400);
  }
  const dates = n.filter(e => e.tagName === 'text' && e.attrs.y > 380).map(e => {
    const l = e.textContent.length * 7.2, x = Number(e.attrs.x), a = e.attrs['text-anchor'];
    return a === 'end' ? [x - l, x] : a === 'middle' ? [x - l / 2, x + l / 2] : [x, x + l];
  }).sort((a, b) => a[0] - b[0]);
  dates.slice(1).forEach((d, i) => assert.ok(d[0] >= dates[i][1], 'dates superposées'));
}

test('accueil : tendance, prix et changement de carburant', async () => {
  const { $ } = await ouvrir('index.html', { fetch: prevision(donnees({ p_baisse: .7, p_stable: .2, p_hausse: .1 })) });
  assert.match($('t-titre').textContent, /Le gazole devrait baisser/);
  assert.match($('t-chances').textContent, /70 %.*20 %.*10 %/);
  assert.ok($('t-essai').hidden && $('pres').hidden);
  assert.match($('px-e10').textContent, /^1,\d{3}$/);
  await $('t-e10').click();
  assert.match($('t-titre').textContent, /Le SP95-E10/);
  assert.equal($('apercu-lien').href, 'previsions.html#c=e10');
  verifierGraphe($('graphe'), 1000);
});
test('accueil : quand faire le plein', async () => {
  const d = donnees({ p_baisse: .7, p_stable: .2, p_hausse: .1 });
  const { $, memoire } = await ouvrir('index.html', { fetch: prevision(d) });
  assert.match($('q-raison').textContent, /Indiquez votre autonomie/);
  $('q-autonomie').value = '400'; $('q-km').value = '40'; await $('q-km').emettre('input');
  assert.match($('q-titre').textContent, /^Attendez/);
  assert.match($('q-reponse').className, /attendre/);
  assert.equal(memoire['cb-km-jour'], '40');
  await $('t-e10').click();
  assert.match($('q-carburant').textContent, /SP95-E10/);
  $('q-autonomie').value = ''; await $('q-autonomie').emettre('input');
  assert.match($('q-titre').textContent, /s'affichera ici/);
  const tard = await ouvrir('index.html', { fetch: prevision(donnees({}, { date_prevision: ilYA(3) })) });
  assert.match(tard.$('q-titre').textContent, /en retard/);
});
test('accueil : la recherche mène aux stations, sans position précise', async () => {
  const { $ } = await ouvrir('index.html', { fetch: service({}), navigateur: position });
  await $('recherche').emettre('submit');
  assert.equal(location.href, 'stations.html#c=gazole&r=10&ici=1');
  $('ville').value = 'Rodez'; $('carburant').value = 'sp98';
  await $('recherche').emettre('submit');
  assert.equal(location.href, 'stations.html#c=sp98&r=10&q=Rodez');
});
test('accueil : prévision en retard ou absente, aucun conseil', async () => {
  const { $ } = await ouvrir('index.html', { fetch: prevision(donnees({}, { date_prevision: ilYA(3) })) });
  assert.match($('t-titre').textContent, /en retard/);
  assert.ok($('t-conseil').hidden && $('t-chances').hidden && $('t-prix').hidden);
  const b = await ouvrir('index.html', { fetch: () => undefined });
  assert.match(b.$('t-titre').textContent, /indisponible/);
  assert.ok(b.$('prix').hidden);
});
test('prévisions : graphique à toutes les largeurs et périodes', async () => {
  for (const largeur of [1100, 700, 330]) {
    const { $ } = await ouvrir('previsions.html', { largeur, hash: '#c=e10', fetch: prevision(donnees()) });
    assert.match($('titre').textContent, /SP95-E10/);
    for (const p of ['30', '90', '365']) { await $('p-' + p).click(); verifierGraphe($('graphe'), largeur); }
    await $('graphe').emettre('pointermove', { clientX: largeur - 15 });
    assert.match($('bulle').textContent, /prévu.*entre/);
    assert.equal($('jours').children.length, 7);
    $('plein').value = '80'; await $('plein').emettre('input');
    assert.equal($('plein-l').textContent, '80 litres');
  }
});
test('comprendre : précision et fiabilité', async () => {
  const { $ } = await ouvrir('comprendre.html', { fetch: prevision(donnees()) });
  assert.match($('precision-texte').textContent, /1,96 c.*2,01 c/);
  assert.match($('fiab-baisse').textContent, /Annoncé 90 %.*60 %/);
  const ancien = donnees(); delete ancien.precision; // fichier d'avant la refonte
  assert.ok((await ouvrir('comprendre.html', { fetch: prevision(ancien) })).$('bloc-precision').hidden);
});
test('stations : Nuces, SP95 ajouté à l’E10, prix ancien signalé, position arrondie', async () => {
  const vus = [];
  const { $ } = await ouvrir('stations.html', { hash: '#c=e10&r=10&ici=1', navigateur: position, fetch: service({
    e10: [station(3, 'e10', 1.905, 8, 2.47), station(4, 'e10', 1.909, 2, 2.41), station(5, 'e10', 1.5, 31, 2.41), station(6, 'e10', 1.95, 0, 2.42), station(7, 'e10', 1.97, 0, 2.42), station(8, 'e10', 1.6, 0, 2.7)],
    sp95: [station(2, 'sp95', 1.99, 3, 2.441)] }, vus) });
  assert.deepEqual($('liste').children.map(li => li.dataset.id), ['4', '6', '7', '2', '3']);
  assert.match($('liste').children[3].textContent, /SP95/);
  assert.match($('liste').children[4].textContent, /il y a 8 jours : à vérifier/);
  assert.match($('sous-titre').textContent, /5 stations.*moyenne locale 1,943/);
  assert.ok(vus.every(u => !u.includes('2.4301')) && vus.some(u => u.includes('POINT(2.43 44.45)')));
  assert.equal(location.hash, '#c=e10&r=10&ici=1');
  // carte, fiche, itinéraire
  const pins = $('carte').enfants[1].children;
  assert.equal(pins.length, 6);
  assert.match(pins[0].className, /prixp un/);
  await pins[1].click();
  assert.ok(!$('fiche').hidden && $('fiche').textContent.includes('RUE 6'));
  assert.equal($('liste').children[1].attrs['aria-current'], 'true');
  await $('fiche').trouver('Y aller').click();
  assert.ok($('aller').ouvert);
  assert.deepEqual($('aller').tous().filter(e => e.tagName === 'a').map(a => a.textContent), ['Plans', 'Google Maps', 'Waze']);
  // tri par distance et favoris
  await $('tri-distance').click();
  assert.equal($('liste').children[0].dataset.id, '6');
  await $('liste').children[0].trouver('☆').click();
  $('f-favoris').checked = true; await $('f-favoris').emettre('change');
  assert.equal($('liste').children.length, 1);
  $('f-24').checked = true; await $('f-24').emettre('change');
  assert.match($('etat').textContent, /Aucune station avec ces filtres/);
  await $('etat').trouver('Retirer').click();
  assert.equal($('liste').children.length, 5);
});
test('stations : toutes les pages de résultats sont lues', async () => {
  const gazole = Array.from({ length: 387 }, (_, i) => station(i, 'gazole', 1.8 + i / 1000, 0, 2.43));
  const { $ } = await ouvrir('stations.html', { hash: '#c=gazole&r=20&lon=2.43&lat=44.45&n=Paris', fetch: service({ gazole }) });
  assert.match($('sous-titre').textContent, /387 stations.*1,993/);
  assert.equal($('liste').children.length, 20);
  await $('plus').click();
  assert.equal($('liste').children.length, 40);
});
test('stations : suggestions de lieux, communes puis adresses', async () => {
  const { $ } = await ouvrir('stations.html', { fetch: service({ gazole: [station(1, 'gazole', 1.9, 0, 2.44)] }) });
  assert.match($('etat').textContent, /Où cherchez-vous/);
  for (const [saisie, attendu] of [['Clairv', /Clairvaux-d'Aveyron 12330 · Aveyron/], ['Nuces', /Place de Nuces 12330 Valady/]]) {
    $('ville').value = saisie; $('ville').emettre('input'); await calme(260);
    assert.ok(!$('idees').hidden); assert.match($('idees').textContent, attendu);
  }
  await $('ville').emettre('keydown', { key: 'ArrowDown' });
  await $('recherche').emettre('submit'); await calme();
  assert.match($('titre').textContent, /Gazole autour de Place de Nuces/);
  assert.match(location.hash, /lon=2.4403.*n=Place\+de\+Nuces/);
});
test('stations : états d’erreur', async () => {
  const refus = { geolocation: { getCurrentPosition: (ok, ko) => ko(Error('refus')) } };
  assert.match((await ouvrir('stations.html', { hash: '#ici=1', navigateur: refus, fetch: service({}) })).$('etat').textContent, /Position indisponible/);
  assert.match((await ouvrir('stations.html', { hash: '#q=Zzz', fetch: service({}) })).$('etat').textContent, /Lieu introuvable/);
  const vide = await ouvrir('stations.html', { hash: '#lon=2.4&lat=44.4&r=10', fetch: service({}) });
  assert.match(vide.$('etat').textContent, /Aucune station.*Chercher à 30 km/);
  assert.match((await ouvrir('stations.html', { hash: '#lon=2.4&lat=44.4', fetch: () => undefined })).$('etat').textContent, /service public des prix ne répond pas/);
  assert.match((await ouvrir('stations.html', { hash: '#lon=abc&lat=999', fetch: service({}) })).$('etat').textContent, /Où cherchez-vous/);
});
test('y.html : la destination est contrôlée', () => {
  const code = lireDoc('y.html').match(/<script>([\s\S]*)<\/script>/)[1];
  const jouer = (hash, userAgent, appli) => {
    const ids = {}, e = i => ids[i] ??= { addEventListener() {} };
    new Function('document', 'location', 'navigator', 'localStorage', code)({ getElementById: e }, { hash }, { userAgent }, { getItem: () => appli ?? null, setItem() {} });
    return ids;
  };
  assert.equal(jouer('#45.7,4.8', 'iPhone').plans.className, 'un');
  assert.equal(jouer('#45.7,4.8', 'iPhone', 'waze').waze.className, 'un');
  assert.equal(jouer('#45.7,-1.5', 'Android').autre.href, 'geo:0,0?q=45.7,-1.5');
  assert.equal(jouer('#javascript:alert(1)', 'iPhone').titre.textContent, 'Adresse illisible');
});
