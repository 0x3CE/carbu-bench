import { $, CARBURANTS, PREVUS, carburantMemorise, choix, dit, el, memoire, nb, signe } from './outils.js';
import { charger, dernier, enRetard, variation } from './donnees.js';
import { FLECHE, chances, conseil } from './tendance.js';
import { courbe, mini } from './graphique.js';
import { formulaire } from './formulaire.js';
import { moi } from './lieux.js';
import { chercher, economie, trier } from './stations.js';
import { contenu, yAller } from './fiche.js';
import { decider, tenue } from './quand.js';

// Recherche : on passe la main à la page Stations. La position exacte n'est jamais mise dans l'adresse.
formulaire(({ ici, lieu, texte, carburant, rayon }) => {
  const p = new URLSearchParams({ c: carburant, r: rayon });
  if (ici) p.set('ici', 1);
  else if (lieu) { p.set('lon', lieu.lon.toFixed(4)); p.set('lat', lieu.lat.toFixed(4)); p.set('n', lieu.nom); }
  else p.set('q', texte);
  location.href = 'stations.html#' + p;
});

let donnees = null, carburant = carburantMemorise(PREVUS);
const tracer = courbe($('graphe'), $('bulle'));

function prixMoyen(k) {
  const c = donnees.carburants[k], v7 = variation(c, 7), v30 = variation(c, 30);
  $('px-' + k).textContent = nb(dernier(c)[1], 3);
  $('pj-' + k).textContent = `Moyenne nationale du ${dit(dernier(c)[0], { day: 'numeric', month: 'long' })}`;
  $('pv-' + k).replaceChildren(...[[v7, '7 jours'], [v30, '30 jours']].filter(([v]) => v != null).map(([v, t]) =>
    el('span', `${v < -.05 ? '↘' : v > .05 ? '↗' : '→'} ${signe(v)} c en ${t}`, v < -.05 ? 'baisse' : v > .05 ? 'hausse' : 'stable')));
  mini($('pm-' + k), c.historique.slice(-30).map(x => x[1]));
}
const saisi = id => $(id).value === '' ? NaN : Number($(id).value);
function quand() {
  const litres = saisi('q-litres'), jours = tenue(saisi('q-autonomie'), saisi('q-km')), retard = enRetard(donnees);
  const r = retard ? { titre: 'Prévision en retard', raison: "Pas de conseil fiable aujourd'hui. Réessayez plus tard.", gain: '' }
    : jours != null && litres > 0 ? decider(donnees.carburants[carburant].previsions, jours, litres) : null;
  $('q-carburant').textContent = `votre plein de ${CARBURANTS[carburant].nom}`;
  $('q-reponse').className = 'reponse ' + (r?.choix ?? '');
  $('q-titre').textContent = r?.titre ?? "Votre conseil s'affichera ici";
  $('q-raison').textContent = r?.raison ?? 'Indiquez votre autonomie, votre trajet par jour et les litres à mettre.';
  $('q-gain').textContent = r?.gain ?? '';
}
function rendre() {
  const c = donnees.carburants[carburant], f = c.previsions.at(-1), retard = enRetard(donnees), t = conseil(f, carburant, retard);
  marquer(carburant);
  $('t-titre').textContent = t.titre; $('t-resume').textContent = t.resume;
  $('t-conseil').textContent = t.conseil; $('t-conseil').hidden = !t.conseil;
  $('t-chances').hidden = $('t-prix').hidden = retard;
  $('t-chances').replaceChildren(...chances(f));
  const base = dernier(c)[1], e = Number(f.variation_c.toFixed(1));
  $('t-avant').textContent = nb(base, 3) + ' €';
  $('t-apres').textContent = `${nb(base + f.variation_c / 100, 3)} € ${FLECHE[e < 0 ? 'baisse' : e > 0 ? 'hausse' : 'stable']}`;
  $('t-essai').hidden = donnees.officielle;
  $('apercu-lien').href = 'previsions.html#c=' + carburant;
  tracer(c, 60);
  quand();
}
const marquer = choix('t', PREVUS, k => { carburant = k; memoire.ecrire('carburant', k); if (donnees) rendre(); });
marquer(carburant);
$('q-km').value = memoire.lire('km-jour', ''); $('q-litres').value = memoire.lire('litres', 50);
for (const [id, cle] of [['q-autonomie'], ['q-km', 'km-jour'], ['q-litres', 'litres']]) $(id).addEventListener('input', () => {
  if (cle && saisi(id) > 0) memoire.ecrire(cle, saisi(id));
  if (donnees) quand();
});

charger().then(d => { donnees = d; PREVUS.forEach(prixMoyen); rendre(); }).catch(() => {
  $('t-titre').textContent = 'Prévision indisponible';
  $('t-resume').textContent = 'Impossible de charger les données. Réessayez dans quelques minutes.';
  $('t-chances').hidden = $('t-prix').hidden = true;
  $('prix').hidden = $('apercu').hidden = $('quand').hidden = true;
}).finally(() => { $('tendance').setAttribute('aria-busy', 'false'); });

// Stations proches : seulement si la personne a déjà autorisé sa position. On ne demande rien ici.
(async () => {
  try {
    if ((await navigator.permissions.query({ name: 'geolocation' })).state !== 'granted') return;
    const lieu = await moi(), k = carburantMemorise(Object.keys(CARBURANTS)), litres = memoire.lire('litres', 50), conso = memoire.lire('conso', 6.5);
    const { liste, moyenne } = await chercher(lieu, k, 10), trois = trier(liste, 'prix').filter(s => !s.vieux).slice(0, 3);
    if (!trois.length) return;
    $('pres-titre').textContent = `${CARBURANTS[k].nom} : les moins chères près de vous`;
    $('pres-liste').replaceChildren(...trois.map(s => el('li', null, 'station', ...contenu(s, economie(s, moyenne, litres, conso), litres), el('div', null, 'actions', yAller(s)))));
    $('pres-lien').href = `stations.html#c=${k}&r=10&ici=1`;
    $('pres').hidden = false;
  } catch { /* cette section est un plus : sans elle, l'accueil reste complet */ }
})();
