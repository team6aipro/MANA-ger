"""Télécharge de VRAIES photos libres de droits pour les plats (Wikimedia Commons).

À lancer sur VOTRE ordinateur (Internet nécessaire) :

    python scripts/telecharger_photos.py              # toutes les recettes sans photo
    python scripts/telecharger_photos.py --refaire shakshuka   # photo suivante pour un plat

Pour chaque plat, le script :
1. cherche des photos sur Wikimedia Commons (banque d'images libres) ;
2. garde UNIQUEMENT les licences libres (domaine public, CC0, CC BY, CC BY-SA) ;
3. enregistre la photo dans data/photos/<id>.jpg ;
4. note l'auteur et la licence dans data/photos/credits.json : l'application affiche
   ce crédit sous la photo, comme l'exigent les licences CC BY.

⚠️ Le choix est AUTOMATIQUE (premier résultat valable) : regardez chaque photo dans
l'application. Si une photo ne correspond pas au plat, lancez --refaire <id>.
"""

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
PHOTOS = RACINE / "data" / "photos"
CREDITS = PHOTOS / "credits.json"
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia demande un User-Agent qui décrit l'outil.
ENTETES = {"User-Agent": "PanierDeLaSemaine/1.0 (projet etudiant; script telecharger_photos.py)"}

# Source des photos : « wikimedia » (sans clé) ou « pexels » (clé gratuite PEXELS_API_KEY).
FOURNISSEUR = "pexels" if "--pexels" in sys.argv else ("themealdb" if "--themealdb" in sys.argv else "wikimedia")

# TheMealDB (sans clé) : correspondances vérifiées à la main, plat de l'appli -> identifiant TheMealDB.
# Seuls les plats qui ressemblent vraiment à la photo sont listés ; les autres gardent leur illustration.
MEALDB = {
    "shakshuka": "52963", "houmous_pita": "53269", "aubergine_tahini_boulgour": "52816",
    "poulet_pommes_de_terre": "52993", "salade_thon_mais": "52852", "chili_boeuf": "52826",
    "saumon_riz_brocoli": "52773", "bol_poulet_teriyaki": "52772", "riz_haricots_rouges": "53506",
    "poulet_coco_riz": "53327", "salade_patate_douce_noix": "53275", "salade_feta_pita": "53491",
    "cuisses_patate_douce": "53287",
}  # fmt: skip

LICENCES_OK = ("public domain", "pd", "cc0", "cc by", "cc-by")
TYPES_OK = ("image/jpeg", "image/png", "image/webp")

# Mots de recherche (en anglais : bien plus de résultats sur Commons).
RECHERCHES = {
    "shakshuka": "shakshuka eggs tomato pan",
    "pates_tomate_fromage": "baked pasta tomato cheese",
    "mujadara": "mujaddara lentils rice onions",
    "poulet_pommes_de_terre": "roast chicken potatoes",
    "taboule_pois_chiches": "tabbouleh salad",
    "houmous_pita": "hummus pita bread",
    "boulettes_boeuf": "beef meatballs tomato sauce",
    "omelette_courgettes": "zucchini omelette",
    "aubergine_tahini_boulgour": "roasted eggplant tahini",
    "gratin_pommes_de_terre": "potato gratin",
    "pates_thon": "pasta tuna",
    "salade_feta_pita": "feta salad cucumber tomato",
    "soupe_lentilles": "lentil soup carrots",
    "poulet_riz_poivrons": "chicken stir fry peppers",
    "pita_fromage_blanc": "pita sandwich cream cheese vegetables",
    "riz_saute_legumes": "fried rice vegetables egg",
    "soupe_patate_douce": "sweet potato soup",
    "curry_pois_chiches": "chickpea coconut curry",
    "couscous_legumes": "vegetable couscous chickpeas",
    "nouilles_tofu": "stir fried noodles tofu",
    "wrap_poulet_houmous": "chicken hummus wrap",
    "pates_champignons_creme": "creamy mushroom pasta",
    "omelette_epinards_feta": "spinach feta omelette",
    "riz_haricots_rouges": "rice kidney beans corn",
    "quesadilla_fromage": "cheese quesadilla",
    "poulet_coco_riz": "coconut chicken rice",
    "cuisses_patate_douce": "roasted chicken thighs sweet potato",
    "chili_boeuf": "chili con carne",
    "salade_thon_mais": "tuna corn tomato salad",
    "saumon_riz_brocoli": "pan seared salmon rice broccoli",
    "pizza_pita": "pita pizza",
    "gratin_brocoli": "broccoli pasta gratin",
    "bowl_houmous": "hummus bowl chickpeas vegetables",
    "boulgour_feta": "bulgur vegetables feta",
    "tofu_epinards_coco": "tofu spinach coconut curry",
    "pates_epinards_feta": "pasta spinach feta",
    "soupe_pois_chiches_epinards": "chickpea spinach soup",
    "sandwich_thon_oeuf": "tuna egg sandwich pita",
    "bol_poulet_teriyaki": "chicken teriyaki rice bowl",
    "nouilles_cacahuete": "peanut noodles",
    "salade_patate_douce_noix": "sweet potato salad walnuts feta",
}


def texte_simple(html_ou_texte: str) -> str:
    """Enlève les balises HTML (le champ « Artist » de Commons en contient souvent)."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html_ou_texte or "")).strip()


def licence_libre(nom_licence: str) -> bool:
    n = nom_licence.lower()
    return any(n.startswith(pref) for pref in LICENCES_OK) and "nc" not in n and "nd" not in n


def candidats(reponse_api: dict) -> list[dict]:
    """Transforme la réponse de l'API en liste de photos utilisables, dans l'ordre de pertinence."""
    pages = sorted(reponse_api.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        licence = meta.get("LicenseShortName", {}).get("value", "")
        if info.get("mime") not in TYPES_OK or not licence_libre(licence) or not info.get("thumburl"):
            continue
        out.append(
            {
                "fichier": p.get("title", ""),
                "url_image": info["thumburl"],
                "page": info.get("descriptionurl", ""),
                "auteur": texte_simple(meta.get("Artist", {}).get("value", "")) or "auteur inconnu",
                "licence": licence,
                "url_licence": meta.get("LicenseUrl", {}).get("value", ""),
            }
        )
    return out


def ouvrir(req, delai: int = 60):
    """urlopen avec nouvelle tentative (attente croissante) quand Wikimedia répond « trop de requêtes »."""
    for essai in range(5):
        try:
            return urllib.request.urlopen(req, timeout=delai)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or essai == 4:
                raise
            time.sleep(10 * (essai + 1))


def candidats_pexels(reponse_api: dict) -> list[dict]:
    """Réponse de l'API Pexels -> photos utilisables (licence Pexels : usage libre, crédit apprécié)."""
    out = []
    for p in reponse_api.get("photos", []):
        url = (p.get("src") or {}).get("large")
        if not url:
            continue
        out.append(
            {
                "fichier": f"pexels-{p['id']}",
                "url_image": url,
                "page": p.get("url", ""),
                "auteur": p.get("photographer") or "auteur inconnu",
                "licence": "Licence Pexels",
                "url_licence": "https://www.pexels.com/license/",
                "alt": p.get("alt", ""),
            }
        )
    return out


def chercher_pexels(mots: str) -> list[dict]:
    """Recherche sur Pexels. La clé (PEXELS_API_KEY) vient de l'environnement ou de .env : jamais dans le code."""
    sys.path.insert(0, str(RACINE))
    from core import config

    cle = config.secret("PEXELS_API_KEY") or "cle-geree-par-le-proxy"
    params = urllib.parse.urlencode({"query": mots + " food dish", "per_page": 15, "orientation": "landscape"})
    req = urllib.request.Request(
        "https://api.pexels.com/v1/search?" + params, headers={**ENTETES, "Authorization": cle}
    )
    with ouvrir(req, 30) as r:
        return candidats_pexels(json.load(r))


def chercher_mealdb(id_plat: str) -> list[dict]:
    """Photo d'un plat TheMealDB (https://www.themealdb.com), choisi à la main dans MEALDB."""
    ident = MEALDB.get(id_plat)
    if not ident:
        return []
    req = urllib.request.Request(f"https://www.themealdb.com/api/json/v1/1/lookup.php?i={ident}", headers=ENTETES)
    with ouvrir(req, 30) as r:
        meal = (json.load(r).get("meals") or [None])[0]
    if not meal or not meal.get("strMealThumb"):
        return []
    return [
        {
            "fichier": f"themealdb-{ident}",
            "url_image": meal["strMealThumb"],
            "page": f"https://www.themealdb.com/meal/{ident}",
            "auteur": "TheMealDB",
            "licence": "Photo TheMealDB (usage non commercial)",
            "url_licence": "https://www.themealdb.com/api.php",
        }
    ]


def chercher(mots: str, id_plat: str = "") -> list[dict]:
    if FOURNISSEUR == "themealdb":
        return chercher_mealdb(id_plat)
    if FOURNISSEUR == "pexels":
        return chercher_pexels(mots)
    return chercher_wikimedia(mots)


def chercher_wikimedia(mots: str) -> list[dict]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{mots} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": "15",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": "800",
    }
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=ENTETES)
    with ouvrir(req, 30) as r:
        return candidats(json.load(r))


def enregistrer_en_base(id_recette: str, choix: dict, nom_fichier: str) -> None:
    """Crédit aussi dans la table `photos` (en plus de credits.json, qui reste la copie versionnée)."""
    sys.path.insert(0, str(RACINE))
    from core import db

    db.ecrire_photo(id_recette, nom_fichier, choix["auteur"], choix["licence"], choix["page"], FOURNISSEUR)


def main():
    PHOTOS.mkdir(parents=True, exist_ok=True)
    credits = json.loads(CREDITS.read_text(encoding="utf-8")) if CREDITS.exists() else {}
    a_refaire = sys.argv[sys.argv.index("--refaire") + 1] if "--refaire" in sys.argv else None
    if a_refaire and a_refaire not in RECHERCHES:
        sys.exit(f"Identifiant inconnu : {a_refaire}. Choix : {', '.join(RECHERCHES)}")

    for id_recette, mots in RECHERCHES.items():
        if a_refaire and id_recette != a_refaire:
            continue
        deja = [f for f in PHOTOS.glob(f"{id_recette}.*")]
        if deja and not a_refaire:
            print(f"✓ {id_recette} : photo déjà présente")
            continue
        refuses = credits.get(id_recette, {}).get("refuses", [])
        if a_refaire and id_recette in credits:
            refuses.append(credits[id_recette]["fichier"])
        pris = {c["fichier"] for k, c in credits.items() if k != id_recette}  # une photo = un seul plat
        try:
            choix = next(
                (c for c in chercher(mots, id_recette) if c["fichier"] not in refuses and c["fichier"] not in pris),
                None,
            )
        except Exception as e:
            print(f"✗ {id_recette} : ÉCHEC de la recherche ({type(e).__name__}: {e})")
            continue
        if choix is None:
            print(f"✗ {id_recette} : aucune photo libre trouvée")
            continue
        req = urllib.request.Request(choix["url_image"], headers=ENTETES)
        try:
            with ouvrir(req) as r:
                donnees = r.read()
        except Exception as e:
            print(f"✗ {id_recette} : téléchargement impossible ({type(e).__name__}) ; relancez le script")
            continue
        for f in deja:
            f.unlink()
        ext = ".png" if choix["url_image"].lower().endswith(".png") else ".jpg"
        (PHOTOS / f"{id_recette}{ext}").write_bytes(donnees)
        credits[id_recette] = {**choix, "refuses": refuses}
        enregistrer_en_base(id_recette, choix, f"{id_recette}{ext}")
        time.sleep(0 if FOURNISSEUR == "themealdb" else 4)  # Wikimedia limite le rythme des requêtes
        print(f"✓ {id_recette} : {choix['fichier']} — {choix['auteur']} ({choix['licence']})")

    CREDITS.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nTerminé. Relancez l'application et vérifiez chaque photo.")


if __name__ == "__main__":
    main()
