import { $, CARBURANTS, PREVUS, carburantMemorise, choix, court, dit, el, lireHash, long, memoire, nb, signe, tableau } from './outils.js';
import { charger, dernier, enRetard, variation } from './donnees.js';
import { CONFIANCE, FLECHE, chances, conseil, force, issues, motDuJour, ronds } from './tendance.js';
import { courbe } from './graphique.js';

let donnees = null, periode = '90', carburant = PREVUS.includes(lireHash().c) ? lireHash().c : carburantMemorise(PREVUS);
const tracer = courbe($('graphe'), $('bulle'));

function carteDuJour(x, base) {
  const { sens, mot } = motDuJour(x), r = ronds(x), fleche = el('span', FLECHE[sens], 'fleche ' + sens);
  fleche.setAttribute('aria-hidden', 'true');
  const barre = el('div', null, 'barre', ...issues(x).map(([n, p]) => { const d = el('div', null, n); d.style.flex = `${p} 1 0`; return d; }));
  barre.setAttribute('role', 'img');
  barre.setAttribute('aria-label', Object.entries(r).map(([n, v]) => `${n} ${v}`).join(', '));
  return el('li', null, '', el('strong', dit(x.date, { weekday: 'short', day: 'numeric' })), fleche,
    el('b', nb(base + x.variation_c / 100, 3) + ' €'), el('span', signe(x.variation_c) + ' c', 'ecart'), el('span', mot, 'mot'), barre);
}
function plein() {
  const c = donnees.carburants[carburant], f = c.previsions.at(-1), l = Number($('plein').value), base = dernier(c)[1], e = l * f.variation_c / 100;
  $('plein-l').textContent = l + ' litres';
  $('plein-0').textContent = nb(l * base, 2) + ' €'; $('plein-7').textContent = nb(l * base + e, 2) + ' €';
  $('plein-date').textContent = `prévu ${long(f.date)}`;
  $('plein-ecart').textContent = `Écart prévu : ${signe(e, 2)} €. Il peut aller de ${signe(l * f.bas_c / 100, 2)} € à ${signe(l * f.haut_c / 100, 2)} €, 8 fois sur 10 selon le modèle.`;
}
function rendre() {
  const c = donnees.carburants[carburant], p = c.previsions, f = p.at(-1), base = dernier(c)[1], retard = enRetard(donnees), t = conseil(f, carburant, retard);
  marquerCarburant(carburant); marquerPeriode(periode);
  $('titre').textContent = t.titre; $('resume').textContent = t.resume; $('conseil').textContent = t.conseil; $('conseil').hidden = !t.conseil;
  $('chances').hidden = retard; $('chances').replaceChildren(...chances(f));
  $('essai').hidden = donnees.officielle;
  $('actuel').textContent = nb(base, 3) + ' €'; $('actuel-date').textContent = `moyenne du ${court(dernier(c)[0])}`;
  $('prevu').textContent = nb(base + f.variation_c / 100, 3) + ' €'; $('prevu-date').textContent = `${long(f.date)}, soit ${signe(f.variation_c)} c`;
  $('fourchette').textContent = `${nb(base + f.bas_c / 100, 2)} à ${nb(base + f.haut_c / 100, 2)} €`;
  $('confiance').textContent = retard ? 'Prévision en retard' : CONFIANCE[force(f)];
  const v = variation(c, 30);
  $('evolution').textContent = v == null ? '' : `En 30 jours, ${CARBURANTS[carburant].le} a varié de ${signe(v)} c par litre.`;
  $('jours').replaceChildren(...p.map(x => carteDuJour(x, base)));
  tableau($('tableau'), ['Date', 'Prix prévu', 'Écart', '8 fois sur 10', 'Baisse', 'Stable', 'Hausse'],
    p.map(x => [court(x.date), nb(base + x.variation_c / 100, 3) + ' €', signe(x.variation_c) + ' c', `${signe(x.bas_c)} à ${signe(x.haut_c)} c`, ...Object.values(ronds(x))]));
  plein(); tracer(c, Number(periode));
}
const marquerCarburant = choix('c', PREVUS, k => { carburant = k; memoire.ecrire('carburant', k); if (donnees) rendre(); });
const marquerPeriode = choix('p', ['30', '90', '365'], n => { periode = n; if (donnees) rendre(); });
$('plein').value = memoire.lire('litres', 50);
$('plein').addEventListener('input', () => { memoire.ecrire('litres', Number($('plein').value)); if (donnees) plein(); });

charger().then(d => { donnees = d; rendre(); }).catch(() => {
  $('titre').textContent = 'Prévision indisponible'; $('resume').textContent = 'Impossible de charger les données. Réessayez dans quelques minutes.';
  $('details').hidden = $('chances').hidden = true;
});
