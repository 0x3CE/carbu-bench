// Lecture des probabilités. Règles notées dans JOURNAL.md : ne pas les changer ici seulement.
import { CARBURANTS, el, long, majuscule } from './outils.js';

export const issues = x => [['baisse', x.p_baisse], ['stable', x.p_stable], ['hausse', x.p_hausse]];
export const premier = x => issues(x).reduce((a, b) => b[1] > a[1] ? b : a);
export const FLECHE = { baisse: '↘', stable: '→', hausse: '↗', flou: '?' };
const NOM = { baisse: 'Baisse', stable: 'Stable', hausse: 'Hausse' };
const VERBE = { baisse: 'baisser', stable: 'rester stable', hausse: 'augmenter' };

/** Pourcentages entiers dont la somme fait toujours 100. */
export function ronds(x) {
  const v = issues(x).map(([n, p]) => ({ n, e: Math.floor(p * 100), r: p * 100 % 1 }));
  let reste = 100 - v.reduce((a, b) => a + b.e, 0);
  [...v].sort((a, b) => b.r - a.r).forEach(q => { if (reste-- > 0) q.e++; });
  return Object.fromEntries(v.map(q => [q.n, q.e + ' %']));
}
/** net : une chance sur deux ou plus ; penche : 10 points d'avance sur le sens opposé ; sinon flou. */
export function force(x) {
  const [n, p] = premier(x);
  return p >= .5 ? 'net' : n !== 'stable' && Math.abs(x.p_baisse - x.p_hausse) >= .1 ? 'penche' : 'flou';
}
export const CONFIANCE = { net: 'Tendance marquée', penche: 'Tendance fragile', flou: 'Pas de tendance claire' };

/** Texte de synthèse d'une prévision à 7 jours. Aucun conseil si la prévision est en retard. */
export function conseil(f, carburant, retard) {
  const [n, p] = premier(f), q = long(f.date), { le, nom } = CARBURANTS[carburant], N = majuscule(le);
  if (retard) return { titre: 'Prévision en retard', resume: "La mise à jour de la nuit manque : pas de tendance fiable aujourd'hui.", conseil: '' };
  const prudence = p >= .6 && n === 'hausse' ? ' À ce niveau, le modèle est un peu trop sûr de lui pour les hausses.' : '';
  if (force(f) === 'net') return {
    titre: `${N} devrait ${VERBE[n]} cette semaine`, resume: `Notre prévision d'ici ${q}.${prudence}`,
    conseil: { baisse: "Vous pouvez attendre pour faire le plein.", stable: 'Rien ne presse pour faire le plein.', hausse: 'Faites le plein sans tarder.' }[n] };
  if (force(f) === 'penche') return {
    titre: `${N} pourrait ${VERBE[n]} cette semaine`,
    resume: `D'ici ${q}, la ${n} est le scénario le plus probable, mais elle a moins d'une chance sur deux.`,
    conseil: 'Rien ne presse, la tendance est fragile.' };
  return { titre: `${nom} : pas de tendance claire cette semaine`, resume: `D'ici ${q}, le prix peut baisser comme monter.`, conseil: 'Rien ne presse pour faire le plein.' };
}
/** Les trois chances, en grand. */
export function chances(x) {
  const tete = premier(x)[0], r = ronds(x);
  return issues(x).map(([n]) => {
    const i = el('i', FLECHE[n]);
    i.setAttribute('aria-hidden', 'true');
    return el('li', null, n === tete ? 'un' : '', i, el('b', r[n]), el('span', NOM[n]));
  });
}
/** Résumé court d'un jour, pour les cartes des sept prochains jours. */
export function motDuJour(x) {
  const [n] = premier(x), f = force(x);
  if (f === 'flou') return { sens: 'flou', mot: 'Incertain' };
  const plutot = { baisse: 'Plutôt en baisse', stable: 'Plutôt stable', hausse: 'Plutôt en hausse' }[n];
  return { sens: n, mot: `${f === 'penche' ? 'Peut-être en ' + n : plutot} (${ronds(x)[n]})` };
}
