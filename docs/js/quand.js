// « Quand faire le plein ? » Règles notées dans JOURNAL.md : ne pas les changer ici seulement.
import { age, long, nb, signe } from './outils.js';
import { force, premier } from './tendance.js';

export const MARGE_KM = 50; // autonomie toujours gardée en réserve

/** Nombre de jours tenables avec l'autonomie affichée, ou null si la saisie est incomplète. */
export function tenue(autonomie, kmJour) {
  if (!(autonomie >= 0 && kmJour > 0)) return null;
  return Math.max(0, Math.floor((autonomie - MARGE_KM) / kmJour));
}

/** Conseil personnel : { choix, titre, raison, gain }. choix : 'aujourdhui', 'attendre' ou 'libre'. */
export function decider(previsions, jours, litres) {
  const tient = `Vous pouvez tenir environ ${jours} jour${jours > 1 ? 's' : ''}, en gardant ${MARGE_KM} km de marge.`;
  if (jours < 1) return { choix: 'aujourdhui', titre: "Faites le plein aujourd'hui", raison: `Votre autonomie ne permet pas d'attendre demain en gardant ${MARGE_KM} km de marge.`, gain: '' };
  // Le lendemain de la prévision, « aujourd'hui » est déjà son premier jour
  const depart = previsions.find(x => age(x.date) === 0)?.variation_c ?? 0;
  const possibles = previsions.filter(x => age(x.date) < 0 && -age(x.date) <= jours);
  if (!possibles.length) return null;
  const fin = possibles.at(-1), [sens] = premier(fin), euros = c => litres * (c - depart) / 100;
  const net = force(fin) === 'net';
  const fourchette = x => {
    const bas = euros(x.bas_c), haut = euros(x.haut_c), si = `Si vous attendez ${long(x.date)}`;
    return (bas < 0 && haut > 0 ? `${si}, vous pouvez gagner jusqu'à ${nb(-bas, 2)} € ou payer jusqu'à ${nb(haut, 2)} € de plus`
      : `${si}, votre plein changera de ${signe(bas, 2)} à ${signe(haut, 2)} €`) + ', 8 fois sur 10 selon le modèle.';
  };
  if (net && sens === 'hausse' && euros(fin.variation_c) >= .005) return {
    choix: 'aujourdhui', titre: "Faites le plein aujourd'hui",
    raison: `${tient} Mais une hausse est probable d'ici ${long(fin.date)}.`,
    gain: `Gain estimé : ${nb(euros(fin.variation_c), 2)} € sur ${nb(litres, 0)} litres. ${fourchette(fin)}` };
  const mieux = possibles.reduce((a, b) => b.variation_c < a.variation_c ? b : a);
  if (net && sens === 'baisse' && euros(mieux.variation_c) <= -.005) return {
    choix: 'attendre', titre: `Attendez ${long(mieux.date)}`,
    raison: `${tient} Une baisse est probable d'ici ${long(fin.date)}.`,
    gain: `Gain estimé : ${nb(-euros(mieux.variation_c), 2)} € sur ${nb(litres, 0)} litres. ${fourchette(mieux)}` };
  return { choix: 'libre', titre: "Choisissez le jour qui vous arrange",
    raison: `${tient} D'ici ${long(fin.date)}, ${net && sens === 'stable' ? 'le prix devrait peu bouger' : "aucune tendance n'est assez nette pour vous conseiller un jour précis"}.`,
    gain: fourchette(fin) };
}
