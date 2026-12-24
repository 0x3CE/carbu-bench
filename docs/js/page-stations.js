import { $, CARBURANTS, bouton, choix, el, lireHash, majuscule, memoire, nb } from './outils.js';
import { lieux, moi } from './lieux.js';
import { chercher, economie, trier } from './stations.js';
import { contenu, yAller } from './fiche.js';
import { creerCarte } from './carte.js';
import { formulaire } from './formulaire.js';

const E = { lieu: null, carburant: 'gazole', rayon: 10, liste: [], moyenne: null, tri: 'prix', choisie: null, montrees: 20, visibles: [] };
let essai = 0;
const favoris = new Set(memoire.lire('favoris', []));
const litres = () => Math.min(200, Math.max(5, Number($('litres').value) || 50)), conso = () => Math.min(30, Math.max(2, Number($('conso').value) || 6.5));
const gain = s => economie(s, E.moyenne, litres(), conso());
$('litres').value = memoire.lire('litres', 50); $('conso').value = memoire.lire('conso', 6.5);

const carte = creerCarte($('carte'), s => choisir(s, false));
const marquerVue = choix('vue', ['liste', 'carte'], v => vue(v));
const marquerTri = choix('tri', ['prix', 'distance', 'affaire'], t => { E.tri = t; E.montrees = 20; afficher(); });
function vue(v) { $('resultats').dataset.vue = v; marquerVue(v); }
vue('liste'); marquerTri('prix');

function message(titre, texte, ...actions) {
  $('etat').replaceChildren(el('h2', titre), el('p', texte), ...actions);
  $('etat').hidden = false; $('liste').replaceChildren(); $('plus').hidden = true; $('outils').hidden = true;
  $('liste').setAttribute('aria-busy', 'false');
}
function attente(texte) {
  message(texte, '');
  $('etat').hidden = true; $('titre').textContent = texte;
  $('liste').setAttribute('aria-busy', 'true');
  $('liste').replaceChildren(...Array.from({ length: 4 }, () => el('li', null, 'station squelette', el('b'), el('span'), el('span'))));
  fermerFiche(); carte.poser([], E.lieu);
}
function fermerFiche() { E.choisie = null; $('fiche').hidden = true; carte.choisir(null); marquerLigne(); }
function marquerLigne() { for (const li of $('liste').children) li.setAttribute('aria-current', !!E.choisie && li.dataset.id === String(E.choisie.id)); }
function choisir(s, centrer) {
  E.choisie = s;
  $('fiche').replaceChildren(bouton('×', 'fermer', fermerFiche, 'Fermer la fiche'), ...contenu(s, gain(s), litres()), el('div', null, 'actions', yAller(s)));
  $('fiche').hidden = false;
  carte.choisir(s, centrer);
  marquerLigne();
  if (!centrer) [...$('liste').children].find(li => li.dataset.id === String(s.id))?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}
function etoile(s) {
  const b = bouton('', 'etoile', () => {
    favoris.has(s.id) ? favoris.delete(s.id) : favoris.add(s.id);
    memoire.ecrire('favoris', [...favoris]); peindre();
    if ($('f-favoris').checked) afficher();
  });
  const peindre = () => { const oui = favoris.has(s.id); b.textContent = oui ? '★' : '☆'; b.setAttribute('aria-pressed', oui); b.setAttribute('aria-label', `Favori : ${s.adresse}`); };
  peindre();
  return b;
}
function afficher() {
  marquerTri(E.tri);
  $('aide-tri').hidden = E.tri !== 'affaire';
  const garde = E.liste.filter(s => (!$('f-24').checked || s.automate) && (!$('f-favoris').checked || favoris.has(s.id)));
  const l = E.visibles = trier(garde, E.tri, gain), nom = CARBURANTS[E.carburant].nom;
  $('titre').textContent = `${nom} autour de ${E.lieu.nom}`;
  $('sous-titre').textContent = `${l.length} station${l.length > 1 ? 's' : ''} à ${E.rayon} km maximum`
    + (E.moyenne ? ` · moyenne locale ${nb(E.moyenne, 3)} €` : ' · trop peu de prix récents pour une moyenne locale');
  $('outils').hidden = false; $('etat').hidden = true; $('liste').setAttribute('aria-busy', 'false');
  fermerFiche();
  carte.poser(l, E.lieu);
  if (!l.length) {
    message('Aucune station avec ces filtres', 'Retirez un filtre pour revoir les stations trouvées.', bouton('Retirer les filtres', 'principal', () => { $('f-24').checked = $('f-favoris').checked = false; afficher(); }));
    return;
  }
  $('liste').replaceChildren(...l.slice(0, E.montrees).map(s => {
    const li = el('li', null, 'station', etoile(s), ...contenu(s, gain(s), litres()),
      el('div', null, 'actions', yAller(s), bouton('Voir sur la carte', 'lien', () => { vue('carte'); choisir(s, true); })));
    li.dataset.id = s.id;
    return li;
  }));
  $('plus').hidden = l.length <= E.montrees;
  marquerLigne();
}
async function lancer({ ici, lieu, texte, carburant, rayon }) {
  const n = ++essai;
  Object.assign(E, { carburant, rayon, montrees: 20, lieu: lieu ?? null });
  try {
    if (ici) { attente('Recherche de votre position…'); lieu = await moi(); }
    else if (texte) {
      attente('Recherche du lieu…');
      try { [lieu] = await lieux(texte, 1); } catch { if (n === essai) message('Recherche indisponible', 'Le service des lieux ne répond pas. Réessayez dans un instant.'); return; }
      if (n === essai && !lieu) { $('titre').textContent = 'Lieu introuvable'; message('Lieu introuvable', "Vérifiez l'orthographe, ou essayez avec un code postal."); return; }
    }
  } catch {
    if (n === essai) { $('titre').textContent = 'Position indisponible'; message('Position indisponible', "Votre position est refusée ou introuvable. Tapez une ville, une adresse ou un code postal ci-dessus."); }
    return;
  }
  if (n !== essai) return;
  E.lieu = lieu;
  // adresse à partager ou à recharger ; « autour de moi » n'y écrit jamais la position
  history.replaceState(null, '', '#' + new URLSearchParams(lieu.moi ? { c: carburant, r: rayon, ici: 1 } : { c: carburant, r: rayon, lon: lieu.lon.toFixed(4), lat: lieu.lat.toFixed(4), n: lieu.nom }));
  attente('Recherche des stations…');
  let r;
  try { r = await chercher(lieu, carburant, rayon); }
  catch {
    if (n === essai) { $('titre').textContent = 'Prix indisponibles'; message('Prix indisponibles', 'Le service public des prix ne répond pas.', bouton('Réessayer', 'principal', () => lancer({ lieu, carburant, rayon }))); }
    return;
  }
  if (n !== essai) return;
  Object.assign(E, r);
  const e = rayon / 111, cercle = [{ lon: lieu.lon, lat: lieu.lat - e }, { lon: lieu.lon, lat: lieu.lat + e }];
  if (!E.liste.length) {
    $('titre').textContent = 'Aucune station trouvée'; $('sous-titre').textContent = '';
    message('Aucune station trouvée', `Aucun prix récent pour ${CARBURANTS[carburant].le} à moins de ${rayon} km.`,
      ...(rayon < 30 ? [bouton('Chercher à 30 km', 'principal', () => { $('rayon').value = '30'; lancer({ lieu, carburant, rayon: 30 }); })] : []));
    carte.cadrer(cercle); return;
  }
  afficher();
  if (E.visibles.length) carte.cadrer([lieu, ...E.visibles.slice(0, 8).map(s => s.geom)]);
}

formulaire(lancer);
$('plus').addEventListener('click', () => { E.montrees += 20; afficher(); });
for (const id of ['f-24', 'f-favoris']) $(id).addEventListener('change', afficher);
for (const [id, lire] of [['litres', litres], ['conso', conso]]) $(id).addEventListener('change', () => { $(id).value = lire(); memoire.ecrire(id, lire()); if (E.lieu && E.liste.length) afficher(); });

// Arrivée depuis l'accueil ou un lien partagé
const h = lireHash(), nombre = (v, a, b) => v != null && v !== '' && Number(v) >= a && Number(v) <= b;
if (CARBURANTS[h.c]) $('carburant').value = h.c;
if (['5', '10', '20', '30'].includes(h.r)) $('rayon').value = h.r;
const depart = { carburant: $('carburant').value, rayon: Number($('rayon').value) };
if (h.ici) lancer({ ici: true, ...depart });
else if (nombre(h.lon, -180, 180) && nombre(h.lat, -85, 85)) { $('ville').value = h.n ?? ''; lancer({ lieu: { lon: Number(h.lon), lat: Number(h.lat), nom: h.n || 'ce lieu' }, ...depart }); }
else if (h.q) { $('ville').value = h.q; lancer({ texte: h.q, ...depart }); }
else {
  $('titre').textContent = 'Trouver une station';
  message('Où cherchez-vous ?', 'Utilisez votre position, ou tapez une ville, une adresse ou un code postal.');
}
