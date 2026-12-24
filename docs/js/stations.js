// Stations (flux instantané de la DGCCRF) : recherche, classement, économie. Aucun affichage ici.
import { age, json } from './outils.js';

const API = 'https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/prix-des-carburants-en-france-flux-instantane-v2/records';
const PAGE = 100, PAGES = 5; // 100 lignes au plus par requête
export const ROUTE = 1.3;    // la route est environ 30 % plus longue que la ligne droite

export const km = (a, b) => {
  const r = Math.PI / 180, x = (b.lon - a.lon) * r * Math.cos((a.lat + b.lat) / 2 * r), y = (b.lat - a.lat) * r;
  return 6371 * Math.hypot(x, y);
};

async function lire(k, lieu, rayon, filtre = '') {
  // position arrondie à 0,01° (1 km environ) : on demande un peu plus large, puis on mesure ici
  const page = i => json(API + '?' + new URLSearchParams({
    limit: PAGE, offset: i * PAGE, order_by: `${k}_prix,id`,
    select: `id,adresse,ville,cp,geom,${k}_prix,${k}_maj,${k}_rupture_type,horaires_automate_24_24,services_service`,
    where: `within_distance(geom,geom'POINT(${lieu.lon.toFixed(2)} ${lieu.lat.toFixed(2)})',${rayon + 1}km) and ${k}_prix is not null${filtre}`,
  }));
  const un = await page(0), n = Math.min(PAGES, Math.ceil((un.total_count ?? 0) / PAGE));
  const suite = await Promise.all(Array.from({ length: Math.max(0, n - 1) }, (_, i) => page(i + 1)));
  return [un, ...suite].flatMap(d => d.results)
    .filter(s => s.geom && s[k + '_maj'] && !s[k + '_rupture_type'])
    .map(s => ({
      id: s.id, adresse: s.adresse || 'Adresse non précisée', ville: `${s.cp ?? ''} ${s.ville ?? ''}`.trim(), geom: s.geom,
      prix: s[k + '_prix'], maj: s[k + '_maj'], carburant: k, km: km(lieu, s.geom), age: age(s[k + '_maj']),
      automate: s.horaires_automate_24_24 === 'Oui', services: Array.isArray(s.services_service) ? s.services_service : [],
    }));
}

/**
 * Stations autour d'un lieu. Un prix de 8 à 30 jours est gardé mais marqué « vieux » ; au-delà il est écarté.
 * Une voiture à l'E10 roule aussi au SP95 : on l'ajoute là où l'E10 manque.
 */
export async function chercher(lieu, carburant, rayon) {
  const lots = await Promise.all([lire(carburant, lieu, rayon),
    ...(carburant === 'e10' ? [lire('sp95', lieu, rayon, ' and e10_prix is null')] : [])]);
  const liste = lots.flat().filter(s => s.km <= rayon && s.age <= 30).map(s => ({ ...s, vieux: s.age > 7 }));
  const recents = liste.filter(s => !s.vieux && s.carburant === carburant);
  const moyenne = recents.length >= 3 ? recents.reduce((a, s) => a + s.prix, 0) / recents.length : null;
  return { liste, moyenne };
}

/** Gain sur un plein par rapport à la moyenne locale, trajet aller-retour déduit. Null si on ne peut pas le dire. */
export function economie(s, moyenne, litres, conso) {
  if (moyenne == null || s.vieux) return null;
  const plein = (moyenne - s.prix) * litres, trajet = 2 * s.km * ROUTE * conso / 100 * s.prix;
  return { plein, trajet, net: plein - trajet };
}
/** Tri par « prix », « distance » ou « affaire » ; les prix anciens restent toujours après les autres. */
export function trier(liste, tri, gain) {
  const cle = { prix: s => s.prix, distance: s => s.km, affaire: s => -(gain(s)?.net ?? -1e9) }[tri];
  return [...liste].sort((a, b) => !!a.vieux - !!b.vieux || cle(a) - cle(b) || a.km - b.km);
}
