// Prévisions et historique, préparés chaque nuit par scripts/page.py.
import { age } from './outils.js';

const DIRECT = 'https://raw.githubusercontent.com/0x3CE/carbu-bench/main/docs/donnees.json';
const lire = u => fetch(u, { cache: 'no-cache' }).then(r => { if (!r.ok) throw Error(r.status); return r.json(); });

/** La version du dépôt est la plus fraîche ; à défaut, celle livrée avec le site. */
export const charger = () => lire(DIRECT).catch(() => lire('donnees.json'));
export const enRetard = d => age(d.date_prevision) > 1;
export const dernier = c => c.historique.at(-1);
/** Variation en c/L sur n jours, ou null si l'historique est trop court. */
export const variation = (c, n) => c.historique.length > n ? (dernier(c)[1] - c.historique.at(-1 - n)[1]) * 100 : null;
