// Faux navigateur minimal : assez pour exécuter les pages sans dépendance. Il ne remplace pas un vrai rendu.
import { readFileSync } from 'node:fs';
export const DOCS = new URL('../../docs/', import.meta.url);
export const lireDoc = f => readFileSync(new URL(f, DOCS), 'utf8');

class Element {
  constructor(balise, doc) { Object.assign(this, { tagName: balise, doc, attrs: {}, enfants: [], style: {}, dataset: new Proxy({}, { set: (o, k, v) => { o[k] = String(v); return true; } }), ecoute: {}, texte: '', className: '', hidden: false, value: '', checked: false, clientWidth: doc.largeur, clientHeight: 400, offsetWidth: 170 }); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  append(...x) { this.enfants.push(...x); }
  prepend(...x) { this.enfants.unshift(...x); }
  replaceChildren(...x) { this.enfants = x; this.texte = ''; }
  get children() { return this.enfants.filter(x => x instanceof Element); }
  get firstElementChild() { return this.children[0]; }
  set textContent(t) { this.texte = String(t); this.enfants = []; }
  get textContent() { return [this.texte, ...this.enfants.map(x => x instanceof Element ? x.textContent : x)].filter(Boolean).join(' '); }
  addEventListener(t, f) { (this.ecoute[t] ??= []).push(f); }
  emettre(t, e = {}) { return Promise.all((this.ecoute[t] ?? []).map(f => f({ target: this, button: 0, preventDefault() {}, ...e }))); }
  click() { return this.emettre('click'); }
  tous() { return [this, ...this.children.flatMap(x => x.tous())]; }
  trouver(texte) { return this.tous().find(x => x.tagName === 'button' && x.textContent.includes(texte)); }
  getBoundingClientRect() { return { left: 0, top: 0 }; }
  hasPointerCapture() { return true; } setPointerCapture() {} scrollIntoView() {}
  closest() { return null; } showModal() { this.ouvert = true; } close() { this.ouvert = false; }
}
let version = 0;
/** Charge docs/<fichier> et son script. Options : hash, largeur, fetch(url), navigator, memoire. */
export async function ouvrir(fichier, { hash = '', largeur = 1000, fetch, navigateur = {}, memoire = {} } = {}) {
  const html = lireDoc(fichier), doc = { largeur }, ids = {};
  for (const [, balise, attributs] of html.matchAll(/<([a-z0-9]+)\b([^>]*)>/g)) {
    const id = attributs.match(/\bid="([^"]+)"/)?.[1];
    if (!id) continue;
    if (ids[id]) throw Error(`${fichier} : identifiant en double ${id}`);
    const e = ids[id] = new Element(balise, doc);
    e.hidden = /\shidden\b/.test(attributs);
    e.value = attributs.match(/\bvalue="([^"]*)"/)?.[1] ?? '';
  }
  const poser = (k, value) => Object.defineProperty(globalThis, k, { value, configurable: true, writable: true });
  poser('document', { getElementById: i => { if (!ids[i]) throw Error(`${fichier} : #${i} absent`); return ids[i]; }, createElement: b => new Element(b, doc), createElementNS: (_, b) => new Element(b, doc) });
  poser('location', { hash, href: 'https://exemple.fr/carbu-bench/' + fichier });
  poser('history', { replaceState: (a, b, u) => { location.hash = u; } });
  poser('navigator', { userAgent: 'Macintosh', ...navigateur });
  poser('localStorage', { getItem: k => memoire[k] ?? null, setItem: (k, v) => { memoire[k] = v; } });
  poser('ResizeObserver', class { observe() {} });
  poser('window', { addEventListener() {} });
  poser('fetch', async u => { const r = await fetch(String(u)); return r === undefined ? { ok: false, status: 404 } : { ok: true, json: async () => r }; });
  const script = html.match(/<script type="module" src="([^"]+)"/)[1];
  await import(new URL(`${script}?v=${++version}`, DOCS).href);
  await calme();
  return { $: i => ids[i], ids, memoire };
}
export const calme = (ms = 25) => new Promise(r => setTimeout(r, ms));
export const ilYA = n => { const d = new Date(); d.setDate(d.getDate() - n); return d.toLocaleDateString('sv-SE'); };

/** Données de prévision fabriquées, datées d'aujourd'hui, au format de scripts/page.py. */
export function donnees(derniere = {}, plus = {}) {
  const carburant = () => ({
    historique: Array.from({ length: 365 }, (_, i) => [ilYA(365 - i), 1.9 + Math.sin(i / 20) / 20]),
    previsions: Array.from({ length: 7 }, (_, i) => ({ h: i + 1, date: ilYA(-i - 1), variation_c: -.2 * i, bas_c: -1 - i, haut_c: 1 + i, p_baisse: .2, p_stable: .6, p_hausse: .2, ...(i === 6 ? derniere : {}) })),
  });
  return { date_prevision: ilYA(0), officielle: true, carburants: { gazole: carburant(), e10: carburant() },
    suivi: { gazole: { jours: 0 }, e10: { jours: 0 } },
    fiabilite: ['baisse', 'hausse'].map(issue => ({ issue, annonce: 90, observe: 60, n: 200 })),
    precision: { gazole: [{ h: 1, modele: .34, naif: .37 }, { h: 7, modele: 1.96, naif: 2.01 }], e10: [{ h: 7, modele: 1.5, naif: 1.56 }] }, ...plus };
}
