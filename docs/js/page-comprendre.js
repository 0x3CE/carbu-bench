import { $, CARBURANTS, PREVUS, carburantMemorise, choix, el, memoire, nb } from './outils.js';
import { charger } from './donnees.js';

let donnees = null, carburant = carburantMemorise(PREVUS);

function barre(nom, valeur, max, classe, texte) {
  const d = el('div', null, 'piste', el('i', null, classe));
  d.firstElementChild.style.width = Math.max(1, valeur / max * 100) + '%';
  return el('div', null, 'mesure', el('span', nom), d, el('b', texte));
}
function precision() {
  const l = donnees.precision?.[carburant] ?? [];
  $('bloc-precision').hidden = !l.length;
  if (!l.length) return;
  marquer(carburant);
  const max = Math.max(...l.flatMap(x => [x.naif, x.modele])), f = l.at(-1);
  $('precision-texte').textContent = `À 7 jours, notre prévision pour ${CARBURANTS[carburant].le} se trompe en moyenne de ${nb(f.modele, 2)} c par litre. Dire « le prix ne bougera pas » donne ${nb(f.naif, 2)} c.`;
  $('precision').replaceChildren(...l.map(x => el('li', null, '', el('strong', x.h === 1 ? 'À 1 jour' : `À ${x.h} jours`),
    barre('Carbu-Bench', x.modele, max, 'nous', nb(x.modele, 2) + ' c'), barre('Prix inchangé', x.naif, max, 'repere', nb(x.naif, 2) + ' c'))));
}
function fiabilite() {
  for (const n of ['baisse', 'hausse']) $('fiab-' + n).replaceChildren(...donnees.fiabilite.filter(x => x.issue === n).map(x =>
    el('li', null, '', el('strong', `Annoncé ${x.annonce} %`), barre('Arrivé', x.observe, 100, n, x.observe + ' %'))));
  $('suivi').textContent = PREVUS.map(k => {
    const u = donnees.suivi?.[k];
    return u?.jours ? `${CARBURANTS[k].nom} : ${u.jours} prévision${u.jours > 1 ? 's' : ''} à 7 jours vérifiée${u.jours > 1 ? 's' : ''}, ${nb(u.erreur, 1)} c d'erreur moyenne.` : '';
  }).filter(Boolean).join(' ') || "Aucune prévision à 7 jours n'est encore arrivée à échéance. Les résultats s'afficheront ici.";
}
const marquer = choix('m', PREVUS, k => { carburant = k; memoire.ecrire('carburant', k); if (donnees) precision(); });
charger().then(d => { donnees = d; precision(); fiabilite(); }).catch(() => {
  $('bloc-precision').hidden = $('bloc-fiabilite').hidden = true;
  $('erreur').hidden = false;
});
