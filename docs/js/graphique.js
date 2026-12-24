// Courbe « observé puis prévu », et mini-courbe. SVG dessiné à la largeur réelle.
import { court, el, jour, long, nb, svg as s } from './outils.js';

const TRAIT = { fill: 'none', 'stroke-width': 2.5, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' };

export function mini(cadre, valeurs) {
  const L = 120, H = 36, a = Math.min(...valeurs), e = Math.max(...valeurs) - a || 1;
  const p = valeurs.map((v, i) => [i / (valeurs.length - 1) * (L - 8) + 3, H - 5 - (v - a) / e * (H - 10)]);
  cadre.setAttribute('viewBox', `0 0 ${L} ${H}`);
  cadre.replaceChildren(
    s('path', { ...TRAIT, d: p.map(([x, y], i) => (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1)).join(''), stroke: 'var(--moyen)' }),
    s('circle', { cx: p.at(-1)[0], cy: p.at(-1)[1], r: 3.5, fill: 'var(--moyen)' }));
}

export function courbe(cadre, bulle) {
  let carburant = null, jours = 90, repere = null, actif = -1;

  function dessiner() {
    const L = cadre.clientWidth, H = cadre.clientHeight;
    if (!carburant || !L) return;
    const m = { g: 46, d: 14, h: 26, b: 28 }, c = carburant, [veille, base] = c.historique.at(-1);
    const pts = c.historique.slice(-jours).map(([d, v]) => ({ d, v }));
    const fut = c.previsions.map(x => ({ d: x.date, n: base + x.variation_c / 100, b: base + x.bas_c / 100, t: base + x.haut_c / 100 }));
    const t0 = jour(pts[0].d), t1 = jour(fut.at(-1).d);
    const v = [...pts.map(p => p.v), ...fut.flatMap(f => [f.b, f.t])], ecart = Math.max(...v) - Math.min(...v);
    const pas = [.01, .02, .05, .1, .2].find(q => ecart / q <= 5) ?? .5;
    const y0 = Math.floor(Math.min(...v) / pas) * pas, y1 = Math.ceil(Math.max(...v) / pas) * pas;
    const X = d => m.g + (jour(d) - t0) / (t1 - t0) * (L - m.g - m.d), Y = q => m.h + (y1 - q) / (y1 - y0) * (H - m.h - m.b);
    const ligne = (a, f) => a.map((p, i) => (i ? 'L' : 'M') + X(p.d).toFixed(1) + ' ' + Y(f(p)).toFixed(1)).join('');
    const o = [], xj = X(veille), fin = fut.at(-1);
    // la partie prévue est posée sur un fond teinté
    o.push(s('rect', { x: xj, y: m.h, width: L - m.d - xj, height: H - m.h - m.b, fill: 'var(--fond)' }));
    for (let q = y0; q <= y1 + pas / 2; q += pas) o.push(
      s('line', { x1: m.g, x2: L - m.d, y1: Y(q), y2: Y(q), stroke: 'var(--trait)' }),
      s('text', { x: m.g - 6, y: Y(q) + 4, 'text-anchor': 'end' }, nb(q, 2)));
    const k = Math.ceil(pts.length / Math.max(2, Math.floor(L / 170)));
    for (let i = 0; i < pts.length && (!i || X(pts[i].d) < L - m.d - 100); i += k)
      o.push(s('text', { x: X(pts[i].d), y: H - 8, 'text-anchor': i ? 'middle' : 'start' }, court(pts[i].d)));
    o.push(s('text', { x: L - m.d, y: H - 8, 'text-anchor': 'end' }, court(fin.d)));
    o.push(s('text', { x: L - m.d, y: 16, 'text-anchor': 'end', class: 'fort' }, 'Prévision'));
    const F = [{ d: veille, n: base, b: base, t: base }, ...fut];
    o.push(s('path', { d: ligne(F, p => p.t) + ligne([...F].reverse(), p => p.b).replace('M', 'L') + 'Z', fill: 'var(--moyen)', 'fill-opacity': .18 }));
    o.push(s('path', { ...TRAIT, d: ligne(pts, p => p.v), stroke: 'var(--encre)' }));
    o.push(s('path', { ...TRAIT, d: ligne(F, p => p.n), stroke: 'var(--moyen)', 'stroke-dasharray': '1 5' }));
    o.push(s('circle', { cx: X(fin.d), cy: Y(fin.n), r: 5, fill: 'var(--moyen)', stroke: '#fff', 'stroke-width': 2 }));
    const vis = s('line', { y1: m.h, y2: H - m.b, stroke: 'var(--gris)', visibility: 'hidden' });
    o.push(vis);
    cadre.replaceChildren(...o);
    repere = { L, vis, tout: [
      ...pts.map(p => ({ d: p.d, x: X(p.d), v: p.v, mot: 'prix observé' })),
      ...fut.map(f => ({ d: f.d, x: X(f.d), v: f.n, mot: 'prévu', zone: `entre ${nb(f.b, 3)} et ${nb(f.t, 3)} €` }))] };
    montrer(-1);
  }
  function montrer(i) {
    actif = i;
    if (!repere) return;
    bulle.hidden = i < 0;
    repere.vis.setAttribute('visibility', i < 0 ? 'hidden' : 'visible');
    if (i < 0) return;
    const p = repere.tout[i];
    repere.vis.setAttribute('x1', p.x); repere.vis.setAttribute('x2', p.x);
    bulle.replaceChildren(el('span', long(p.d)), el('b', nb(p.v, 3) + ' €'), el('span', p.mot), ...(p.zone ? [el('span', p.zone)] : []));
    const l = bulle.offsetWidth;
    bulle.style.left = Math.max(0, Math.min(repere.L - l, p.x > repere.L / 2 ? p.x - l - 12 : p.x + 12)) + 'px';
  }
  cadre.addEventListener('pointermove', e => {
    if (!repere) return;
    const x = e.clientX - cadre.getBoundingClientRect().left, t = repere.tout;
    montrer(t.reduce((k, p, i) => Math.abs(p.x - x) < Math.abs(t[k].x - x) ? i : k, 0));
  });
  cadre.addEventListener('pointerleave', () => montrer(-1));
  cadre.addEventListener('blur', () => montrer(-1));
  cadre.addEventListener('keydown', e => {
    if (!repere || !['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    e.preventDefault();
    const n = repere.tout.length;
    montrer(actif < 0 ? n - 1 : Math.max(0, Math.min(n - 1, actif + (e.key === 'ArrowRight' ? 1 : -1))));
  });
  new ResizeObserver(dessiner).observe(cadre);
  return (c, n = jours) => { carburant = c; jours = n; dessiner(); };
}
