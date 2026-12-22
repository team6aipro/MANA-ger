"""Carte « Tinder » : glisser la carte (souris ou doigt), flèches du clavier, vrais boutons accessibles.

Composant Streamlit v2 (code de confiance, écrit ici). Les données du plat passent par `data` et sont
affichées avec `textContent` : jamais de HTML venant d'une recette (qui peut être écrite par l'IA).
Renvoie {"action": like|dislike|superlike|passer|annuler, "id": id_recette} à Python.
"""

import streamlit as st

CSS = """
:host { display: block; }
* { box-sizing: border-box; }
.zone { font-family: 'Rubik', system-ui, sans-serif; color: var(--st-text-color, #2B2622); max-width: 560px; margin: 0 auto; }
.pile { position: relative; touch-action: pan-y; user-select: none; -webkit-user-select: none; }
.carte { background: var(--st-secondary-background-color, #fff); border: 1px solid rgba(128,128,128,.25); border-radius: 24px;
         overflow: hidden; box-shadow: 0 12px 32px rgba(60,40,20,.18); cursor: grab; will-change: transform;
         transition: transform .28s cubic-bezier(.2,.8,.2,1), opacity .28s; }
.carte.glisse { transition: none; cursor: grabbing; }
.carte.sortie { opacity: 0; }
.photo { position: relative; height: 270px; display: flex; align-items: center; justify-content: center;
         background: linear-gradient(135deg, #E7EEDB, #C9DBAE); font-size: 5rem; overflow: hidden; }
.photo.halavi { background: linear-gradient(135deg, #DDE9F1, #B5CFE1); }
.photo.bassari { background: linear-gradient(135deg, #FBE1DD, #F0B0A8); }
.photo img { width: 100%; height: 100%; object-fit: cover; display: block; pointer-events: none; }
.tampon { position: absolute; top: 18px; padding: .2rem .8rem; border: 3px solid; border-radius: 10px; font-weight: 800;
          font-size: 1.4rem; letter-spacing: .05em; opacity: 0; background: rgba(255,255,255,.85); pointer-events: none; }
.t-like { left: 16px; color: #2E6B3B; transform: rotate(-12deg); }
.t-dislike { right: 16px; color: #B3261E; transform: rotate(12deg); }
.t-superlike { left: 50%; margin-left: -60px; color: #8A5A00; }
.corps { padding: 1rem 1.2rem 1.2rem; }
h3 { margin: 0 0 .5rem; font-size: 1.4rem; line-height: 1.2; }
.chips { display: flex; flex-wrap: wrap; gap: .35rem; margin-bottom: .6rem; }
.chip { font-size: .875rem; padding: .15rem .65rem; border-radius: 999px; background: rgba(128,128,128,.18); }
.chip.parve { background: #E7EEDB; color: #3F5522; } .chip.halavi { background: #DDE9F1; color: #234A63; }
.chip.bassari { background: #FBE1DD; color: #9B231B; }
.meta { display: flex; justify-content: space-between; font-weight: 700; margin-bottom: .4rem; }
.ing { margin: 0; opacity: .8; font-size: .95rem; }
.actions { display: flex; justify-content: center; align-items: center; gap: .9rem; margin-top: 1.1rem; }
button { font: inherit; cursor: pointer; border-radius: 999px; border: 2px solid rgba(128,128,128,.35);
         background: var(--st-secondary-background-color, #fff); color: inherit; min-width: 52px; min-height: 52px;
         display: inline-flex; align-items: center; justify-content: center; gap: .3rem; padding: 0 1rem; font-size: 1rem;
         transition: transform .12s, box-shadow .12s; }
button:hover { transform: translateY(-2px); box-shadow: 0 6px 14px rgba(0,0,0,.15); }
button:focus-visible { outline: 3px solid var(--st-primary-color, #1A5FB4); outline-offset: 3px; }
button:disabled { opacity: .4; cursor: not-allowed; transform: none; box-shadow: none; }
.b-grand { min-width: 64px; min-height: 64px; font-size: 1.6rem; padding: 0; }
.b-non { color: #B3261E; border-color: #B3261E; } .b-oui { color: #2E6B3B; border-color: #2E6B3B; }
.b-star { color: #8A5A00; border-color: #D98E04; }
.b-petit { font-size: .95rem; }
.aide { text-align: center; font-size: .875rem; opacity: .75; margin: .9rem 0 0; }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 480px) { .photo { height: 210px; } h3 { font-size: 1.2rem; } }
@media (prefers-reduced-motion: reduce) { .carte, button { transition: none; } }
"""

HTML = """
<div class="zone" role="group" aria-label="Carte de recette à noter">
  <div class="pile"><article class="carte" id="carte" tabindex="-1">
    <div class="photo" id="photo"><span class="tampon t-like" aria-hidden="true">J'AIME</span>
      <span class="tampon t-dislike" aria-hidden="true">NON</span><span class="tampon t-superlike" aria-hidden="true">J'ADORE</span></div>
    <div class="corps"><h3 id="nom"></h3><div class="chips" id="chips"></div>
      <div class="meta"><span id="duree"></span><span id="cout"></span></div><p class="ing" id="ing"></p></div>
  </article></div>
  <div class="actions">
    <button class="b-grand b-non" id="b-dislike" aria-label="Pas pour moi (flèche gauche)">✖</button>
    <button class="b-grand b-star" id="b-superlike" aria-label="J'adore (flèche haut)">★</button>
    <button class="b-grand b-oui" id="b-like" aria-label="J'aime (flèche droite)">♥</button>
  </div>
  <div class="actions">
    <button class="b-petit" id="b-annuler" aria-label="Annuler le dernier choix (retour arrière)">↩ Annuler</button>
    <button class="b-petit" id="b-passer" aria-label="Passer cette recette (flèche bas)">Passer ⏭</button>
  </div>
  <p class="aide">Glissez la carte, ou utilisez les flèches du clavier : ← non · → j'aime · ↑ j'adore · ↓ passer</p>
  <div class="sr" role="status" id="etat"></div>
</div>
"""

JS = """
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const $ = (id) => parentElement.getElementById ? parentElement.getElementById(id) : parentElement.querySelector('#' + id);
  const carte = $('carte'), photo = $('photo');
  if (!data || !carte) return;

  // --- contenu : uniquement textContent (jamais innerHTML avec des données) ---
  $('nom').textContent = data.nom;
  $('duree').textContent = data.minutes ? '⏱ ' + data.minutes + ' min' : '';
  $('cout').textContent = data.cout || '';
  $('ing').textContent = data.ingredients || '';
  photo.classList.add(data.cacherout || 'parve');
  if (data.photo && /^data:image\\/(jpeg|png|webp);base64,/.test(data.photo)) {
    const img = document.createElement('img'); img.src = data.photo; img.alt = 'Photo du plat : ' + data.nom;
    photo.insertBefore(img, photo.firstChild);
  } else {
    const e = document.createElement('span'); e.textContent = data.emoji || '🍽️'; e.setAttribute('aria-hidden', 'true');
    photo.insertBefore(e, photo.firstChild);
  }
  (data.chips || []).forEach((c) => {
    const s = document.createElement('span'); s.className = 'chip ' + (c.cle || ''); s.textContent = c.texte;
    if (c.aide) s.title = c.aide; $('chips').appendChild(s);
  });
  $('b-annuler').disabled = !data.peut_annuler;
  $('etat').textContent = data.nom + '. ' + data.position;

  let envoye = false;
  const reduit = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function envoyer(action) {
    if (envoye) return; envoye = true;
    setTriggerValue('choix', { action: action, id: data.id });
  }
  function lancer(action) {
    if (envoye) return;
    if (action === 'annuler' || action === 'passer' || reduit) { envoyer(action); return; }
    const dx = action === 'like' ? 700 : action === 'dislike' ? -700 : 0;
    const dy = action === 'superlike' ? -700 : 0;
    carte.classList.remove('glisse');
    carte.style.transform = 'translate(' + dx + 'px,' + dy + 'px) rotate(' + dx / 25 + 'deg)';
    carte.classList.add('sortie');
    setTimeout(() => envoyer(action), 260);
  }

  // --- boutons ---
  ['dislike', 'superlike', 'like', 'annuler', 'passer'].forEach((a) => { $('b-' + a).onclick = () => lancer(a); });

  // --- glisser (souris, doigt, stylet) ---
  let x0 = 0, y0 = 0, dx = 0, dy = 0, drag = false;
  const tamp = (cls) => photo.querySelector('.' + cls);
  carte.addEventListener('pointerdown', (e) => {
    if (envoye) return; drag = true; x0 = e.clientX; y0 = e.clientY; carte.classList.add('glisse');
    carte.setPointerCapture(e.pointerId);
  });
  carte.addEventListener('pointermove', (e) => {
    if (!drag) return; dx = e.clientX - x0; dy = e.clientY - y0;
    carte.style.transform = 'translate(' + dx + 'px,' + Math.min(dy, 0) + 'px) rotate(' + dx / 25 + 'deg)';
    tamp('t-like').style.opacity = Math.max(0, Math.min(dx / 110, 1));
    tamp('t-dislike').style.opacity = Math.max(0, Math.min(-dx / 110, 1));
    tamp('t-superlike').style.opacity = Math.max(0, Math.min(-dy / 110, 1)) * (Math.abs(dy) > Math.abs(dx) ? 1 : 0);
  });
  const fin = () => {
    if (!drag) return; drag = false; carte.classList.remove('glisse');
    if (dx > 110) lancer('like'); else if (dx < -110) lancer('dislike'); else if (dy < -110) lancer('superlike');
    else { carte.style.transform = ''; ['t-like', 't-dislike', 't-superlike'].forEach((c) => { tamp(c).style.opacity = 0; }); }
    dx = dy = 0;
  };
  carte.addEventListener('pointerup', fin); carte.addEventListener('pointercancel', fin);

  // --- clavier (sur toute la page, tant que l'on n'écrit pas dans un champ) ---
  const touches = { ArrowLeft: 'dislike', ArrowRight: 'like', ArrowUp: 'superlike', ArrowDown: 'passer', Backspace: 'annuler' };
  const clavier = (e) => {
    const t = e.target; if (t && (/INPUT|TEXTAREA|SELECT/.test(t.tagName) || t.isContentEditable)) return;
    const a = touches[e.key]; if (!a || (a === 'annuler' && !data.peut_annuler)) return;
    e.preventDefault(); lancer(a);
  };
  window.addEventListener('keydown', clavier);
  return () => window.removeEventListener('keydown', clavier);
}
"""

_composant = st.components.v2.component("carte_swipe", html=HTML, css=CSS, js=JS)


def carte_swipe(donnees: dict, cle: str):
    """Affiche la carte ; renvoie {"action", "id"} quand l'utilisateur a choisi, sinon None."""
    resultat = _composant(data=donnees, key=cle, on_choix_change=lambda: None, height="content")
    return resultat.choix
