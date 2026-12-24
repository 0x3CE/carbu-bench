// Formulaire de recherche, commun à l'accueil et à la page Stations.
import { $, CARBURANTS, carburantMemorise, el, memoire } from './outils.js';
import { lieux } from './lieux.js';

/** Appelle valider({ici | lieu | texte, carburant, rayon}). Champ vide : autour de moi. */
export function formulaire(valider) {
  const champ = $('ville'), liste = $('idees');
  let idees = [], rang = -1, frappe = 0, attente, choisi = null;

  $('carburant').value = carburantMemorise(Object.keys(CARBURANTS));
  $('rayon').value = String(memoire.lire('rayon', 10));

  const envoyer = ou => {
    fermer();
    const carburant = $('carburant').value, rayon = Number($('rayon').value);
    memoire.ecrire('carburant', carburant); memoire.ecrire('rayon', rayon);
    valider({ ...ou, carburant, rayon });
  };
  const prendre = lieu => { choisi = lieu; champ.value = lieu.nom; envoyer({ lieu }); };
  function fermer() {
    frappe++; clearTimeout(attente); idees = []; rang = -1; liste.hidden = true;
    champ.setAttribute('aria-expanded', 'false'); champ.setAttribute('aria-activedescendant', '');
  }
  function viser(k) {
    rang = k;
    liste.replaceChildren(...idees.map((lieu, i) => {
      const li = el('li', null, '', el('strong', lieu.nom), el('span', lieu.detail));
      li.id = 'idee-' + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', i === k);
      li.addEventListener('pointerdown', e => e.preventDefault()); // garde le focus dans le champ
      li.addEventListener('click', () => prendre(lieu));
      return li;
    }));
    champ.setAttribute('aria-activedescendant', k < 0 ? '' : 'idee-' + k);
  }
  champ.addEventListener('input', () => {
    const q = champ.value.trim(), n = ++frappe;
    choisi = null; clearTimeout(attente);
    if (q.length < 3 || /^\d{1,4}$/.test(q)) { fermer(); return; }
    attente = setTimeout(async () => {
      try {
        const r = await lieux(q);
        if (n !== frappe) return;
        idees = r; viser(-1); liste.hidden = !r.length; champ.setAttribute('aria-expanded', r.length > 0);
      } catch { if (n === frappe) fermer(); }
    }, 200);
  });
  champ.addEventListener('keydown', e => {
    if (!idees.length) return;
    if (e.key === 'Escape') { e.preventDefault(); fermer(); }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const n = idees.length;
    viser(e.key === 'ArrowDown' ? (rang + 1) % n : rang <= 0 ? n - 1 : rang - 1);
  });
  champ.addEventListener('blur', fermer);
  $('ici').addEventListener('click', () => { champ.value = ''; choisi = null; envoyer({ ici: true }); });
  $('recherche').addEventListener('submit', e => {
    e.preventDefault();
    if (rang >= 0) { prendre(idees[rang]); return; }
    const texte = champ.value.trim();
    envoyer(choisi ? { lieu: choisi } : texte ? { texte } : { ici: true });
  });
}
