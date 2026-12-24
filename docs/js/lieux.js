// Recherche de lieux : communes (geo.api.gouv.fr), puis adresses et lieux-dits (Géoplateforme).
import { json } from './outils.js';

const communes = (q, n) => json('https://geo.api.gouv.fr/communes?' + new URLSearchParams({
  [/^\d{5}$/.test(q) ? 'codePostal' : 'nom']: q, fields: 'nom,centre,codesPostaux,codeDepartement,departement', boost: 'population', limit: n,
})).then(r => r.filter(c => c.centre).map(c => {
  const cp = c.codesPostaux ?? [], [lon, lat] = c.centre.coordinates;
  return { nom: c.nom, detail: [cp.length > 1 ? `${cp[0]} et autres` : cp[0], c.departement?.nom].filter(Boolean).join(' · '), lon, lat };
}));
const adresses = (q, n) => json('https://data.geopf.fr/geocodage/search?' + new URLSearchParams({ q, limit: n, autocomplete: 1 }))
  .then(r => r.features.filter(f => f.properties.type !== 'municipality').map(f => {
    const p = f.properties, [lon, lat] = f.geometry.coordinates;
    return { nom: p.name || p.label, detail: [p.postcode, p.city].filter(Boolean).join(' '), lon, lat };
  }));

/** Jusqu'à n lieux. Le service d'adresses est un complément : s'il échoue, les communes suffisent. */
export async function lieux(q, n = 6) {
  const cp = /^\d{5}$/.test(q), adresse = /\d+\s+\D/.test(q);
  const [a, b] = await Promise.allSettled([communes(q, 4), cp ? [] : adresses(q, 5)]);
  if (a.status === 'rejected' && b.status === 'rejected') throw a.reason;
  const c = a.value ?? [], d = b.value ?? [];
  return (adresse ? [...d, ...c] : [...c, ...d]).slice(0, n);
}
export const moi = () => new Promise((ok, ko) => navigator.geolocation
  ? navigator.geolocation.getCurrentPosition(p => ok({ nom: 'votre position', lon: p.coords.longitude, lat: p.coords.latitude, moi: true }), ko, { timeout: 15000, maximumAge: 300000 })
  : ko(Error('absente')));
