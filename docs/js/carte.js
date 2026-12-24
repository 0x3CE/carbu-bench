// Carte interactive sur fond Plan IGN (WMTS public), sans bibliothèque.
import { bouton, el, nb } from './outils.js';

const TUILE = (z, x, y) => `https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&FORMAT=image/png&TILEMATRIXSET=PM&TILEMATRIX=${z}&TILEROW=${y}&TILECOL=${x}`;
const ZMIN = 5, ZMAX = 18;
export const monde = (p, z) => {
  const n = 256 * 2 ** z, q = p.lat * Math.PI / 180;
  return [(p.lon + 180) / 360 * n, (1 - Math.log(Math.tan(q) + 1 / Math.cos(q)) / Math.PI) / 2 * n];
};
export const terre = (x, y, z) => {
  const n = 256 * 2 ** z;
  return { lon: x / n * 360 - 180, lat: Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI };
};

export function creerCarte(boite, surChoix) {
  const tuiles = el('div'), pins = el('div', null, 'pins'), credit = el('a', '© IGN, Plan IGN', 'credit');
  credit.href = 'https://cartes.gouv.fr'; credit.target = '_blank'; credit.rel = 'noopener';
  tuiles.setAttribute('aria-hidden', 'true');
  boite.prepend(tuiles, pins, el('div', null, 'zoom', bouton('+', '', () => zoomer(1), 'Zoomer'), bouton('−', '', () => zoomer(-1), 'Dézoomer')), credit);
  const K = { z: ZMIN, lon: 2.6, lat: 46.6 };
  let points = [], choisie = null, images = new Map(), cle = '', attente = null;
  const L = () => boite.clientWidth, H = () => boite.clientHeight;

  function cadrer(pts) {
    if (!L()) { attente = pts; return; } // carte masquée sur mobile : on cadrera à l'ouverture
    attente = null;
    let z = 15, b;
    for (; z >= ZMIN; z--) {
      const w = pts.map(p => monde(p, z)), x = w.map(p => p[0]), y = w.map(p => p[1]);
      b = [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)];
      if (z === ZMIN || (b[1] - b[0] < L() - 110 && b[3] - b[2] < H() - 120)) break;
    }
    Object.assign(K, { z }, terre((b[0] + b[1]) / 2, (b[2] + b[3]) / 2 - 15, z));
    dessiner();
  }
  function dessiner() {
    const l = L(), h = H();
    if (!l || !h) return;
    if (attente) { cadrer(attente); return; }
    const [cx, cy] = monde(K, K.z), x0 = cx - l / 2, y0 = cy - h / 2, n = 2 ** K.z, voulu = [];
    for (let y = Math.max(0, Math.floor(y0 / 256)); y <= Math.min(n - 1, Math.floor((y0 + h) / 256)); y++)
      for (let x = Math.floor(x0 / 256); x <= Math.floor((x0 + l) / 256); x++) voulu.push([x, y]);
    const c = K.z + ':' + voulu.join(';');
    if (c !== cle) {
      const suite = new Map();
      for (const [x, y] of voulu) {
        const k = `${K.z}/${x}/${y}`;
        let i = images.get(k);
        if (!i) {
          i = el('img'); i.alt = ''; i.draggable = false;
          i.onerror = () => { i.style.visibility = 'hidden'; };
          i.src = TUILE(K.z, ((x % n) + n) % n, y);
        }
        suite.set(k, i);
      }
      images = suite; cle = c; tuiles.replaceChildren(...images.values());
    }
    voulu.forEach(([x, y]) => {
      const i = images.get(`${K.z}/${x}/${y}`);
      i.style.left = Math.round(x * 256 - x0) + 'px'; i.style.top = Math.round(y * 256 - y0) + 'px';
    });
    // étiquettes dans l'ordre de la liste ; celle qui en chevaucherait une autre devient un point
    const pris = [];
    for (const p of [...points].sort((a, b) => (b.s && b.s === choisie) - (a.s && a.s === choisie))) {
      const [mx, my] = monde(p.geom, K.z), x = mx - x0, y = my - y0;
      p.e.style.left = x + 'px'; p.e.style.top = y + 'px'; p.e.hidden = x < -40 || y < -10 || x > l + 40 || y > h + 50;
      if (!p.s) continue;
      const vue = p.s === choisie, libre = !p.e.hidden && (p.rang < 25 || vue) && pris.every(([a, b]) => Math.abs(a - x) > 72 || Math.abs(b - y) > 40);
      if (libre) pris.push([x, y]);
      p.e.className = !libre ? 'point' : 'prixp' + (p.rang || p.s.vieux ? '' : ' un') + (p.s.vieux ? ' vieux' : '') + (vue ? ' vu' : '');
      p.e.textContent = libre ? nb(p.s.prix, 3) : '';
      p.e.style.zIndex = libre ? (vue ? 100 : 50 - p.rang) : 1;
    }
  }
  function zoomer(d, x = L() / 2, y = H() / 2) {
    const z = Math.max(ZMIN, Math.min(ZMAX, K.z + d));
    if (z === K.z) return;
    const f = 2 ** (z - K.z), [cx, cy] = monde(K, K.z), dx = x - L() / 2, dy = y - H() / 2;
    Object.assign(K, { z }, terre((cx + dx) * f - dx, (cy + dy) * f - dy, z));
    dessiner();
  }
  function glisser(dx, dy) {
    const [x, y] = monde(K, K.z);
    Object.assign(K, terre(x - dx, y - dy, K.z));
    dessiner();
  }

  // souris, doigt et pincement
  const doigts = new Map();
  let trajet = 0, ecart = 0, cumul = 0;
  const ou = e => { const r = boite.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const mesure = () => { const [a, b] = [...doigts.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
  boite.addEventListener('pointerdown', e => {
    if (e.button || e.target.closest?.('.fiche')) return;
    doigts.set(e.pointerId, ou(e));
    if (doigts.size === 1) trajet = 0;
    if (doigts.size === 2) ecart = mesure();
  });
  boite.addEventListener('pointermove', e => {
    const a = doigts.get(e.pointerId);
    if (!a) return;
    const b = ou(e);
    doigts.set(e.pointerId, b);
    trajet += Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (trajet < 5) return; // un simple appui reste un clic
    if (!boite.hasPointerCapture(e.pointerId)) boite.setPointerCapture(e.pointerId);
    glisser((b[0] - a[0]) / doigts.size, (b[1] - a[1]) / doigts.size);
    if (doigts.size !== 2) return;
    const m = mesure(), [p, q] = [...doigts.values()], milieu = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
    if (m > ecart * 1.5) { zoomer(1, ...milieu); ecart = m; } else if (m < ecart / 1.5) { zoomer(-1, ...milieu); ecart = m; }
  });
  for (const n of ['pointerup', 'pointercancel']) window.addEventListener(n, e => doigts.delete(e.pointerId));
  boite.addEventListener('dblclick', e => { if (!e.target.closest('button,a,.fiche')) zoomer(1, ...ou(e)); });
  boite.addEventListener('wheel', e => {
    if (!e.ctrlKey && !e.metaKey) return; // la molette seule fait défiler la page
    e.preventDefault(); cumul -= e.deltaY;
    if (Math.abs(cumul) > 40) { zoomer(Math.sign(cumul), ...ou(e)); cumul = 0; }
  }, { passive: false });
  boite.addEventListener('keydown', e => {
    if (e.target !== boite) return;
    const d = { ArrowLeft: [80, 0], ArrowRight: [-80, 0], ArrowUp: [0, 80], ArrowDown: [0, -80] }[e.key], z = { '+': 1, '=': 1, '-': -1 }[e.key];
    if (d) { e.preventDefault(); glisser(...d); } else if (z) zoomer(z);
  });
  new ResizeObserver(dessiner).observe(boite);

  return {
    /** Pose les stations, dans l'ordre de la liste, et le repère de la personne si on connaît sa position. */
    poser(liste, lieu) {
      points = liste.map((s, rang) => ({ s, rang, geom: s.geom, e: bouton('', '', () => surChoix(s), `${nb(s.prix, 3)} €, ${s.adresse}`) }));
      if (lieu?.moi) points.push({ geom: lieu, e: el('i') });
      pins.replaceChildren(...points.map(p => p.e));
      dessiner();
    },
    cadrer,
    choisir(s, centrer) {
      choisie = s;
      if (s && centrer) { attente = null; Object.assign(K, { z: Math.max(K.z, 14), lon: s.geom.lon, lat: s.geom.lat }); }
      dessiner();
    },
  };
}
