// Petits outils partagés : DOM, formats français, mémoire locale.
export const $ = id => document.getElementById(id);

export const CARBURANTS = {
  gazole: { nom: 'Gazole', le: 'le gazole' },
  e10: { nom: 'SP95-E10', le: 'le SP95-E10' },
  sp95: { nom: 'SP95', le: 'le SP95' },
  sp98: { nom: 'SP98', le: 'le SP98' },
  e85: { nom: 'E85', le: "l'E85" },
};
export const PREVUS = ['gazole', 'e10']; // les seuls que le modèle prévoit
export const majuscule = t => t[0].toUpperCase() + t.slice(1);

/** Crée un élément. Le texte passe toujours par textContent, jamais par du HTML. */
export function el(balise, texte, classe, ...enfants) {
  const e = document.createElement(balise);
  if (texte != null) e.textContent = texte;
  if (classe) e.className = classe;
  if (enfants.length) e.append(...enfants);
  return e;
}
export function bouton(texte, classe, action, etiquette) {
  const b = el('button', texte, classe);
  b.type = 'button';
  if (etiquette) b.setAttribute('aria-label', etiquette);
  b.addEventListener('click', action);
  return b;
}
export function svg(balise, attributs, texte) {
  const e = document.createElementNS('http://www.w3.org/2000/svg', balise);
  for (const k in attributs) e.setAttribute(k, attributs[k]);
  if (texte != null) e.textContent = texte;
  return e;
}

// Une date « AAAA-MM-JJ » est lue comme un jour local, sans décalage de fuseau.
export const jour = s => { const [a, m, j] = s.slice(0, 10).split('-').map(Number); return new Date(a, m - 1, j); };
export const dit = (s, o) => jour(s).toLocaleDateString('fr-FR', o);
export const court = s => dit(s, { day: 'numeric', month: 'short' });
export const long = s => dit(s, { weekday: 'long', day: 'numeric', month: 'long' });
export const age = s => Math.round((new Date().setHours(0, 0, 0, 0) - jour(s)) / 864e5);

export const nb = (v, d = 1) => v.toLocaleString('fr-FR', { minimumFractionDigits: d, maximumFractionDigits: d });
export const signe = (v, d = 1) => (Number(Math.abs(v).toFixed(d)) === 0 ? '' : v < 0 ? '−' : '+') + nb(Math.abs(v), d);

export const json = u => fetch(u, { signal: AbortSignal.timeout(15000) })
  .then(r => { if (!r.ok) throw Error(r.status); return r.json(); });

export const memoire = {
  lire(k, defaut) { try { return JSON.parse(localStorage.getItem('cb-' + k)) ?? defaut; } catch { return defaut; } },
  ecrire(k, v) { try { localStorage.setItem('cb-' + k, JSON.stringify(v)); } catch { /* navigation privée */ } },
};
/** Dernier carburant choisi, s'il est permis sur cette page. */
export const carburantMemorise = (permis = Object.keys(CARBURANTS)) => {
  const c = memoire.lire('carburant', 'gazole');
  return permis.includes(c) ? c : permis[0];
};

// Les paramètres passent après le # : ils ne sont pas envoyés au serveur.
export const lireHash = () => Object.fromEntries(new URLSearchParams(location.hash.slice(1)));

/** Groupe de boutons à choix unique : boutons d'identifiant « prefixe-valeur ». */
export function choix(prefixe, valeurs, action) {
  valeurs.forEach(v => $(`${prefixe}-${v}`).addEventListener('click', () => action(v)));
  return v => valeurs.forEach(x => $(`${prefixe}-${x}`).setAttribute('aria-pressed', x === v));
}
export function tableau(t, tetes, lignes) {
  const tete = el('tr');
  tetes.forEach(x => { const c = el('th', x); c.setAttribute('scope', 'col'); tete.append(c); });
  t.replaceChildren(el('thead', null, '', tete),
    el('tbody', null, '', ...lignes.map(l => el('tr', null, '', ...l.map(x => el('td', x))))));
}
