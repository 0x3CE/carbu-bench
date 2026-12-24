// « Y aller » : liens directs et QR code. Le code mène à y.html, où l'appli se choisit sur le téléphone.
import { $, CARBURANTS, bouton, el, nb, svg } from './outils.js';
import { qr } from './qr.js';

const APPLIS = {
  Plans: g => `https://maps.apple.com/?daddr=${g}`,
  'Google Maps': g => `https://www.google.com/maps/dir/?api=1&destination=${g}`,
  Waze: g => `https://waze.com/ul?ll=${g}&navigate=yes`,
};
const lienTelephone = g => new URL('y.html#' + g, location.href).href;

function image(texte) {
  const m = qr(texte), n = m.length;
  const v = svg('svg', { viewBox: `-4 -4 ${n + 8} ${n + 8}`, role: 'img', 'aria-label': "QR code de l'itinéraire", 'shape-rendering': 'crispEdges' });
  v.append(svg('path', { d: m.flatMap((l, y) => l.flatMap((c, x) => c ? [`M${x} ${y}h1v1h-1z`] : [])).join(''), fill: '#000' }));
  return v;
}
async function partager(s, g, b) {
  const texte = `${CARBURANTS[s.carburant].nom} à ${nb(s.prix, 3)} €, ${s.adresse}, ${s.ville}`, url = lienTelephone(g);
  try {
    if (navigator.share) await navigator.share({ title: 'Carbu-Bench', text: texte, url });
    else { await navigator.clipboard.writeText(`${texte} ${url}`); b.textContent = 'Copié'; }
  } catch (e) { if (e.name !== 'AbortError') b.textContent = 'Partage impossible'; }
}
export function aller(s) {
  const d = $('aller'), g = `${Number(s.geom.lat)},${Number(s.geom.lon)}`;
  const liens = el('div', null, 'liens', ...Object.entries(APPLIS)
    .filter(([nom]) => nom !== 'Plans' || !/Android|Windows|Linux/i.test(navigator.userAgent))
    .map(([nom, url]) => { const a = el('a', nom, 'bouton'); a.href = url(g); a.target = '_blank'; a.rel = 'noopener noreferrer'; return a; }));
  const p = bouton('Partager cette station', 'lien', () => partager(s, g, p));
  const titre = el('h2', 'Y aller');
  titre.id = 'aller-titre';
  d.replaceChildren(bouton('×', 'fermer', () => d.close(), 'Fermer'), titre, el('p', `${s.adresse}, ${s.ville}`),
    el('div', null, 'scan', el('div', null, 'qr', image(lienTelephone(g))),
      el('p', "Scannez avec l'appareil photo : vous choisirez Plans, Google Maps ou Waze sur le téléphone.", 'note'), el('p', 'Ou ouvrir sur cet appareil :')),
    liens, p);
  d.onclick = e => { if (e.target === d) d.close(); };
  d.showModal();
}
