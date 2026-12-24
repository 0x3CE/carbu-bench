// Présentation d'une station : contenu commun à la liste, à la carte et à l'accueil.
import { CARBURANTS, bouton, court, el, nb } from './outils.js';
import { aller } from './itineraire.js';

const distance = s => s.km < 1 ? `${Math.round(s.km * 10) * 100 || 100} m` : `${nb(s.km, 1)} km`;
export const fraicheur = s => s.age === 0 ? `Prix relevé aujourd'hui à ${s.maj.slice(11, 16)}`
  : s.vieux ? `Prix du ${court(s.maj)}, il y a ${s.age} jours : à vérifier` : `Prix relevé le ${court(s.maj)}`;

/** Phrase d'économie, trajet déduit. gain vient de stations.js, ou null. */
export function phraseGain(gain, litres) {
  if (!gain) return null;
  if (gain.net >= .5) return el('p', `Environ ${nb(gain.net, 2)} € d'économie sur ${litres} L, aller-retour déduit`, 'gain');
  if (gain.plein < .5) return null;
  if (gain.net >= .05) return el('p', `Petite économie : ${nb(gain.net, 2)} € sur ${litres} L, aller-retour déduit`, 'gain faible');
  return el('p', `Ne vaut pas un détour : vous gagnez ${nb(gain.plein, 2)} € sur ${litres} L, mais l'aller-retour coûte ${nb(gain.trajet, 2)} € de carburant`, 'gain faible');
  return null;
}
export function contenu(s, gain, litres) {
  const g = phraseGain(gain, litres);
  return [
    el('div', null, 'tarif', el('b', nb(s.prix, 3)), el('span', '€/L'), el('em', CARBURANTS[s.carburant].nom + (s.automate ? ' · 24h/24' : ''))),
    el('strong', s.adresse),
    el('p', `${s.ville} · à ${distance(s)} à vol d'oiseau`),
    ...(g ? [g] : []),
    el('p', fraicheur(s), s.vieux ? 'note vieux' : 'note'),
  ];
}
export const yAller = s => bouton('Y aller', 'principal', () => aller(s), `Y aller : ${s.adresse}`);
