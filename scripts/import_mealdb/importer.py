"""Importe des recettes de TheMealDB (https://www.themealdb.com) dans l'application.

    python scripts/import_mealdb/importer.py            # génère les fichiers data/*_import.json + photos

Entrées (dans ce dossier) : ingredients.txt (EN -> fiche catalogue) et titres.txt (titres français).
Tout ce qui touche à la sécurité (cacherout, allergènes) est CALCULÉ par services/regles.py à partir
des ingrédients : une recette qui ne passe pas la validation n'est pas importée.
"""

import collections
import hashlib
import io
import json
import re
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))

from PIL import Image  # noqa: E402

from services import regles  # noqa: E402

ICI = Path(__file__).parent
DATA = RACINE / "data"
PHOTOS = DATA / "photos"
BASE = "https://www.themealdb.com/api/json/v1/1/"
PORTIONS = 4  # TheMealDB ne donne pas le nombre de portions : on suppose 4
ENTETES = {"User-Agent": "PanierDeLaSemaine/1.0 (projet etudiant)"}
CODES = {
    "gl": "gluten", "la": "lait", "oe": "oeufs", "ar": "arachides", "fc": "fruits_a_coque", "se": "sesame",
    "so": "soja", "po": "poisson", "mo": "moutarde", "ce": "celeri", "su": "sulfites",
}  # fmt: skip
RAYONS = {"L": "Légumes", "V": "Viande & poisson", "O": "Œufs & laitages", "F": "Féculents", "E": "Épicerie"}
HERBES = {"Persil", "Coriandre", "Menthe", "Basilic", "Thym", "Aneth", "Ciboulette", "Romarin", "Sauge", "Marjolaine",
          "Estragon", "Sarriette", "Citronnelle", "Ail", "Gingembre", "Oignons nouveaux", "Échalotes"}  # fmt: skip
CUISINES = {
    "Turkish": "turque", "Spanish": "espagnole", "Algerian": "algérienne", "India": "indienne", "Australian": "australienne",
    "Vietnamese": "vietnamienne", "United States": "américaine", "Filipino": "philippine", "Malaysian": "malaisienne",
    "Russian": "russe", "British": "britannique", "Polish": "polonaise", "Ukrainian": "ukrainienne", "France": "française",
    "Croatian": "croate", "Mexican": "mexicaine", "Chinese": "chinoise", "Moroccan": "marocaine", "Greek": "grecque",
    "Saudi Arabian": "saoudienne", "Egyptian": "égyptienne", "Italian": "italienne", "Syrian": "syrienne",
    "Jamaican": "jamaïcaine", "Canadian": "canadienne", "Tunisian": "tunisienne", "Irish": "irlandaise", "Kenyan": "kényane",
    "Thai": "thaïlandaise", "Japanese": "japonaise", "Portuguese": "portugaise", "Argentina": "argentine",
    "Venezuela": "vénézuélienne", "Norway": "norvégienne", "Netherlands": "néerlandaise", "Slovakia": "slovaque",
}  # fmt: skip


# Photos déjà prises par les recettes de base (scripts/telecharger_photos.py) : une photo = un seul plat.
DEJA_UTILISES = {"52963", "53269", "52816", "52993", "52852", "52826", "52773", "52772", "53506", "53327", "53275",
                 "53491", "53287"}  # fmt: skip


# Même produit que dans le catalogue de base : on garde SA fiche (sinon « éviter la tomate » raterait « Tomates »).
ALIAS = {
    "tomates": "tomate", "carottes": "carotte", "pommes_de_terre": "pomme_de_terre", "poivron_rouge": "poivron",
    "courgettes": "courgette", "pois_chiches_boite": "pois_chiches", "haricots_rouges_boite": "haricots_rouges",
    "mais_boite": "mais", "yaourt_nature": "yaourt", "creme_fraiche": "creme", "blanc_de_poulet": "poulet",
    "cuisses_de_poulet": "cuisses_poulet", "huile_d_olive": "huile_olive", "lait_de_coco": "lait_coco",
    "beurre_de_cacahuete": "beurre_cacahuete",
}  # fmt: skip
GROUPES = {  # cuisine précise -> famille connue du moteur de goûts
    "orientale": "turque algérienne marocaine saoudienne égyptienne syrienne tunisienne",
    "mediterraneenne": "espagnole grecque croate portugaise",
    "asiatique": "indienne vietnamienne philippine malaisienne chinoise thaïlandaise japonaise",
    "italienne": "italienne", "francaise": "française", "mexicaine": "mexicaine",
}  # fmt: skip


def groupe(cuisine: str) -> str:
    return next((g for g, noms in GROUPES.items() if cuisine in noms.split()), "internationale")


def slug(texte: str) -> str:
    t = unicodedata.normalize("NFD", texte.lower().replace("œ", "oe")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def lire_ingredients(existants: dict) -> tuple[dict, dict]:
    """-> (table en->ligne analysée, catalogue {id: fiche})."""
    table, catalogue = {}, {}
    for ligne in (ICI / "ingredients.txt").read_text(encoding="utf-8").splitlines():
        if not ligne.strip() or ligne.startswith("#"):
            continue
        en, fr, emoji, rayon, unite, poids, *reste = ligne.split("|")
        options = "".join(reste)
        codes = re.search(r"#([a-z,]+)", options)
        allergenes = [CODES[c] for c in codes.group(1).split(",") if c] if codes else []
        marque = re.search(r"!(\w)", options)
        drapeau = marque.group(1) if marque else ""
        poids = int(poids)
        info = {"en": en, "fr": fr, "rayon": rayon, "unite": unite, "poids": poids, "drapeau": drapeau}
        ident = ALIAS.get(slug(fr), slug(fr))
        table[en] = {**info, "id": ident}
        if drapeau in ("Z", "X") or ident in catalogue or ident in existants:
            continue
        cacherout = "parve"
        if rayon == "V" and drapeau != "p":
            cacherout = "bassari"
        if drapeau == "b":
            cacherout = "bassari"
        if "lait" in allergenes or (rayon == "O" and drapeau != "p"):
            cacherout = "halavi"
        vegetarien = not (rayon == "V" and drapeau != "p") and drapeau != "b" and "poisson" not in allergenes
        u = "piece" if unite == "p" else unite
        poids_piece = poids if poids > 1 else (30 if u == "piece" else None)
        if rayon in ("L", "V") and (u != "ml"):
            vente = {"type": "poids"}
        else:
            contenu = {"g": 250 if rayon == "O" else 500, "ml": 500, "piece": 10}[u]
            libelle = {"g": f"paquet {contenu} g", "ml": f"bouteille {contenu} ml", "piece": f"sachet de {contenu}"}[u]
            vente = {"type": "paquet", "contenu": contenu, "libelle": libelle}
        fiche = {
            "id": slug(fr), "nom_fr": fr, "unite": u, "vente": vente, "cacherout": cacherout,
            "vegetarien": vegetarien, "gluten": "gluten" in allergenes, "allergenes": sorted(set(allergenes)),
            "principal": rayon in ("V", "F", "L") and fr not in HERBES, "categorie": RAYONS[rayon], "emoji": emoji,
            "codes_barres": {}, "source": "mealdb",
        }  # fmt: skip
        if u == "piece" and vente["type"] == "poids":
            fiche["poids_piece_g"] = poids_piece or 100
        elif poids_piece and u == "g":
            fiche["poids_piece_g"] = poids_piece
        catalogue[fiche["id"]] = fiche
    return table, catalogue


def prix_de(fiche: dict) -> dict:
    """Prix FICTIFS, déterministes. Au kg pour les produits vendus au poids, sinon par paquet."""
    graine = int(hashlib.md5(fiche["id"].encode()).hexdigest()[:6], 16)
    var = 0.8 + (graine % 41) / 100  # 0,80 .. 1,20
    nom = fiche["nom_fr"].lower()
    if fiche["vente"]["type"] == "poids":
        if fiche["categorie"] == "Viande & poisson":
            base = 90 if "agneau" in nom or "chèvre" in nom else 70 if "bœuf" in nom else 38 if "poulet" in nom else 55
            base = 28 if "tofu" in nom else base
        else:
            base = 9
    else:
        base = {"Œufs & laitages": 14, "Féculents": 9, "Épicerie": 11}.get(fiche["categorie"], 10)
        base *= 0.6 if fiche["unite"] == "piece" else 1
    p = base * var
    return {
        "shufersal": round(p * 1.04, 1),
        "rami_levy": round(p * 0.93, 1),
        "osher_ad": round(p * 1.0, 1),
    }


UNITES = {  # mot -> (type, valeur) ; type : "g", "ml", "n" (nombre), "petit"
    "g": ("g", 1), "gram": ("g", 1), "grams": ("g", 1), "kg": ("g", 1000), "oz": ("g", 28), "lb": ("g", 454), "lbs": ("g", 454),
    "ml": ("ml", 1), "l": ("ml", 1000), "cl": ("ml", 10), "litre": ("ml", 1000), "tbsp": ("v", 15), "tbs": ("v", 15),
    "tablespoon": ("v", 15), "tablespoons": ("v", 15), "tsp": ("v", 5), "teaspoon": ("v", 5), "teaspoons": ("v", 5),
    "cup": ("v", 240), "cups": ("v", 240), "can": ("g", 400), "tin": ("g", 400), "tins": ("g", 400), "cans": ("g", 400),
    "handful": ("g", 30), "bunch": ("g", 30), "pinch": ("g", 1), "dash": ("ml", 2), "splash": ("ml", 10),
    "sprigs": ("g", 3), "sprig": ("g", 3), "slice": ("g", 30), "slices": ("g", 30), "knob": ("g", 15), "stick": ("g", 5),
    "sticks": ("g", 5), "pint": ("ml", 570), "packet": ("g", 200), "pack": ("g", 200), "fillets": ("n", 1),
    "cloves": ("n", 1), "clove": ("n", 1), "leaves": ("n", 1), "large": ("n", 1), "medium": ("n", 1), "small": ("n", 1),
}  # fmt: skip


def nombre(txt: str) -> float | None:
    txt = txt.replace("½", " 1/2").replace("¼", " 1/4").replace("¾", " 3/4")
    m = re.match(r"\s*(\d+)?\s*(?:(\d+)/(\d+))?\s*(?:[-–]\s*\d+)?", txt)
    if not m or not (m.group(1) or m.group(2)):
        m2 = re.match(r"\s*(\d*\.\d+)", txt)
        return float(m2.group(1)) if m2 else None
    v = float(m.group(1) or 0)
    if m.group(2):
        v += int(m.group(2)) / int(m.group(3))
    return v


def vers_unite(mesure: str, fiche: dict, info: dict) -> float:
    """Convertit « 2 tbsp », « 400g/14oz », « 1 large »… en quantité totale dans l'unité du catalogue."""
    u = fiche["unite"]
    mini = {"g": 5, "ml": 10, "piece": 1}[u]
    m = (mesure or "").strip().lower()
    n = nombre(m)
    if n is None and fiche["categorie"] == "Féculents" and "farine" not in fiche["nom_fr"].lower():
        return {"g": 300, "ml": 300, "piece": 4}[u]  # riz, pâtes ou pain « to serve » : vraie portion
    if n is None:
        return mini  # « to serve », « pinch »…
    reste = re.sub(r"^[\d\s/.½¼¾\-–]+", "", m)
    mot = re.match(r"([a-zé]+)", reste)
    mot = mot.group(1) if mot else ""
    type_, val = UNITES.get(mot, ("n", 1))
    if type_ == "v":
        type_, val = ("ml", val) if u == "ml" else ("g", val * 0.8)
    total = n * val
    if type_ == "n":
        # un nombre de pièces : converti selon l'unité de l'ingrédient
        if u == "piece":
            return total
        petit = fiche["categorie"] == "Épicerie" or info["fr"] in HERBES
        return total * (info["poids"] if info["poids"] > 1 else 3 if petit else 150)
    if u == "piece":
        # sans poids connu (botte de persil…) : 30 g par pièce
        return total / (fiche.get("poids_piece_g") or (info["poids"] if info["poids"] > 1 else 30))
    return total


def etapes_de(texte: str) -> list[str]:
    lignes = [
        re.sub(r"^\s*(step\s*)?\d+[.:)]?\s*", "", ligne, flags=re.I).strip() for ligne in re.split(r"[\r\n]+", texte)
    ]
    lignes = [ligne for ligne in lignes if len(ligne) > 3 and not re.fullmatch(r"step\s*\d+", ligne, re.I)]
    if len(lignes) <= 2 and lignes:  # un seul bloc : on le coupe par groupes de phrases
        phrases = re.split(r"(?<=[.!?])\s+", " ".join(lignes))
        lignes = [" ".join(phrases[i : i + 2]) for i in range(0, len(phrases), 2)]
    return lignes[:25]


def minutes_de(texte: str) -> tuple[int, int]:
    """(préparation, cuisson) ESTIMÉES : durées citées dans les étapes (borne haute), plus la préparation."""
    t = texte.lower().replace("½", ".5").replace(" .5", ".5")
    t = re.sub(r"half an hour|1/2 an hour", "30 min", t)
    t = re.sub(r"(\d) 1/2", r"\1.5", t)
    for mot, n in (("an", 1), ("one", 1), ("two", 2), ("three", 3), ("four", 4)):
        t = re.sub(rf"\b{mot} (hours?|hrs?|min)", rf"{n} \1", t)
    total = 0.0
    for n1, n2, u in re.findall(r"(\d+(?:\.5)?)\s*(?:(?:-|–|to)\s*(\d+(?:\.5)?)\s*)?-?\s*(min|hour|hr)", t):
        total += float(n2 or n1) * (1 if u == "min" else 60)
    cuisson = round(min(total, 210) / 5) * 5 if total else 25
    return (10 if len(texte) < 600 else 15 if len(texte) < 1500 else 20), max(5, cuisson)


def type_plat(m: dict) -> str:
    nom, cat = m["strMeal"].lower(), m["strCategory"]
    for mots, t in (
        (("soup", "broth", "borsch", "chorba", "corba"), "soupe"),
        (("salad", "slaw", "salsa"), "salade"),
        (("omelette", "tortilla", "shakshuka", "egg", "frittata", "chakchouka"), "oeufs"),
        (
            ("sandwich", "wrap", "burger", "taco", "pita", "bread", "arepa", "kebab", "shawarma", "falafel"),
            "sandwich_wrap",
        ),
        (("pie", "gratin", "casserole", "bake", "lasagn", "moussaka", "pasty", "burek"), "gratin_four"),
        (
            ("rice", "pilaf", "pilau", "biryani", "couscous", "kabsa", "mandi", "koshari", "plov", "risotto"),
            "riz_cereales",
        ),
    ):
        if any(w in nom for w in mots):
            return t
    if cat == "Pasta":
        return "pates"
    return "mijote" if cat in ("Beef", "Lamb", "Goat", "Chicken") else "poele"


NON_CACHER = re.compile(
    r"\b(pork|bacon|ham|lard|pancetta|chorizo|prosciutto|prawns?|shrimps?|squid|crab|lobster|mussels?|clams?|oysters?"
    r"|scallops?|anchov\w+|worcestershire|gelatine?|sausages?)\b(?! mushroom)", re.I)  # fmt: skip
# Mots des étapes (anglais) -> allergène. Les expressions trompeuses sont retirées avant la recherche.
FAUX_AMIS = re.compile(
    r"coconut (milk|cream|butter)|(soy|soya|almond) milk|peanut butter|butter ?beans?|butternut|butterfl\w+|creamy|creamed"
    r"|egg ?plants?|egg[- ]siz\w+|eggshell|nutmeg|cream of tartar", re.I)  # fmt: skip
MOTS_ALLERGENES = {
    "lait": r"\b(milk|butter|cream|cheese|yogh?urt|ghee|feta|parmesan|mozzarella|cheddar)\b",
    "oeufs": r"\b(eggs?|mayo|mayonnaise|yolks?)\b", "arachides": r"\bpeanuts?\b",
    "sesame": r"\b(sesame|tahini)\b", "soja": r"\b(soy|tofu)\b", "moutarde": r"\bmustard\b", "celeri": r"\bcelery\b",
    "fruits_a_coque": r"\b(almonds?|walnuts?|cashews?|pistachios?|hazelnuts?|pine nuts?)\b",
    "gluten": r"\b(flour|bread|breadcrumbs|naan|pasta|noodles|couscous|baguette|toast|buns?|pitt?a)\b",
    "poisson": r"\b(fish|salmon|tuna|cod)\b",
}  # fmt: skip


def cites(texte: str) -> set[str]:
    propre = FAUX_AMIS.sub(" ", texte)
    return {a for a, motif in MOTS_ALLERGENES.items() if re.search(motif, propre, re.I)}


REMPLACE_LAIT = {
    "Beurre": "vegan butter", "Ghee": "vegan butter", "Lait": "soya milk", "Yaourt nature": "_yaourt_soja",
    "Yaourt grec": "_yaourt_soja", "Crème aigre": "_yaourt_soja", "Crème liquide": "_creme_vegetale",
    "Crème légère": "_creme_vegetale", "Crème épaisse": "_creme_vegetale", "Crème fraîche": "_creme_vegetale",
}  # fmt: skip


def adapter(ings: list, table: dict, cat: dict) -> tuple[list, str]:
    """Version cachère d'usage : bouillon de légumes dans un plat au lait, matière grasse et crème végétales
    dans un plat de viande, sauce soja au lieu de la sauce de poisson avec la viande. Le fromage n'est jamais
    remplacé : le plat reste alors un mélange interdit et la validation l'écarte."""
    changes = []

    def remplacer(ident: str, en: str) -> str:
        nouveau = table[en]["id"]
        if nouveau != ident:
            changes.append((cat[ident]["nom_fr"], cat[nouveau]["nom_fr"]))
        return nouveau

    bouillon = lambda i: cat[i]["nom_fr"].startswith("Bouillon de") and cat[i]["cacherout"] == "bassari"  # noqa: E731
    types = {cat[i]["cacherout"] for i, _ in ings if not bouillon(i)}
    if "halavi" in types and "bassari" not in types:
        ings = [(remplacer(i, "vegetable stock") if bouillon(i) else i, q) for i, q in ings]
    if "bassari" in {cat[i]["cacherout"] for i, _ in ings}:
        res = []
        for i, q in ings:
            nom = cat[i]["nom_fr"]
            if cat[i]["cacherout"] == "halavi" and nom in REMPLACE_LAIT:
                i = remplacer(i, REMPLACE_LAIT[nom])
            elif nom == "Sauce de poisson":
                i = remplacer(i, "soy sauce")
            res.append((i, q))
        ings = res
    note = ""
    if changes:
        note = "Version cachère : " + ", ".join(
            f"{b.lower()} au lieu de {a.lower()}" for a, b in dict.fromkeys(changes)
        )
        note += ". Les étapes en anglais citent l'ingrédient d'origine."
    return ings, note


def portionner(ings: list, cat: dict) -> list[dict]:
    """Quantités par personne. 4 portions par défaut ; 6, 8 ou 10 si les quantités sont celles d'un grand plat."""
    total: dict[str, float] = {}
    for i, q in ings:  # un même ingrédient cité deux fois : on additionne
        total[i] = total.get(i, 0) + q
    for n in (PORTIONS, 6, 8, 10):
        res = []
        for i, q in total.items():
            v = max(0.25, round(q / n * 4) / 4) if cat[i]["unite"] == "piece" else max(1, round(q / n))
            res.append({"id": i, "quantite": v})
        if all(r["quantite"] <= regles.QUANTITE_MAX[cat[r["id"]]["unite"]] for r in res):
            break
    return res


def charger_meals() -> list[dict]:
    S = ICI / "meals_cache.json"
    if S.exists():
        return json.loads(S.read_text(encoding="utf-8"))
    out = {}
    for c in "abcdefghijklmnopqrstuvwxyz":
        req = urllib.request.Request(BASE + f"search.php?f={c}", headers=ENTETES)
        for m in json.load(urllib.request.urlopen(req, timeout=30))["meals"] or []:
            out[m["idMeal"]] = m
    S.write_text(json.dumps(list(out.values()), ensure_ascii=False), encoding="utf-8")
    return list(out.values())


def telecharger(couple: tuple[dict, dict]) -> bool:
    r, m = couple
    cible = PHOTOS / f"{r['id']}.jpg"
    if cible.exists():
        return True
    try:
        req = urllib.request.Request(m["strMealThumb"], headers=ENTETES)
        with urllib.request.urlopen(req, timeout=40) as rep:
            im = Image.open(io.BytesIO(rep.read())).convert("RGB")
        im.thumbnail((800, 800))
        im.save(cible, quality=80, optimize=True)
        return True
    except Exception as e:  # photo manquante : la recette garde son illustration
        print("  photo KO", r["id"], type(e).__name__)
        return False


def main() -> None:
    existants = {i["id"]: i for i in json.loads((DATA / "catalogue.json").read_text(encoding="utf-8"))["ingredients"]}
    table, nouveau_cat = lire_ingredients(existants)
    titres = {}
    for ligne in (ICI / "titres.txt").read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            i, t = ligne.split("|", 1)
            titres[i] = ("P", t)
    for ligne in (ICI / "titres_extras.txt").read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            i, genre, t = ligne.split("|", 2)
            titres[i] = (genre, t)
    recettes, rejets, vus = [], {}, set()
    cat_all = {**existants, **nouveau_cat}
    for m in charger_meals():
        mid = m["idMeal"]
        genre, titre = titres.get(mid, ("P", "-"))
        if titre == "-" or mid in DEJA_UTILISES:
            continue
        ings = []
        ok = True
        for k in range(1, 21):
            en = (m.get(f"strIngredient{k}") or "").strip().lower()
            if not en:
                continue
            info = table.get(en)
            if info is None or info["drapeau"] == "X":
                ok = False
                break
            if info["drapeau"] == "Z":
                continue
            fiche = cat_all[info["id"]]
            ings.append((fiche["id"], vers_unite(m.get(f"strMeasure{k}"), fiche, info)))
        if not ok:
            rejets[mid] = "ingrédient inconnu"
            continue
        ings, note = adapter(ings, table, cat_all)
        ings = portionner(ings, cat_all)
        texte = m["strInstructions"] or ""
        if NON_CACHER.search(f"{m['strMeal']} {texte}"):
            rejets[mid] = "ingrédient non cacher cité dans les étapes"
            continue
        etapes = etapes_de(m["strInstructions"] or "")
        prep, cuisson = minutes_de(texte)
        total = prep + cuisson
        r = {
            "id": f"mealdb_{mid}", "nom": titre,
            "description": f"Cuisine {CUISINES.get(m['strArea'], 'du monde')} · recette TheMealDB (étapes en anglais).",
            "ingredients": ings, "etapes": etapes, "source": "mealdb", "minutes": total, "preparation": prep,
            "cuisson": cuisson, "type_plat": {"D": "dessert", "A": "accompagnement"}.get(genre) or type_plat(m),
            "cuisine": groupe(CUISINES.get(m["strArea"], "")), "origine": f"https://www.themealdb.com/meal/{mid}",
        }  # fmt: skip
        princ = next(
            (cat_all[i["id"]]["emoji"] for i in ings if cat_all[i["id"]]["categorie"] == "Viande & poisson"), None
        )
        princ = princ or next((cat_all[i["id"]]["emoji"] for i in ings if cat_all[i["id"]].get("principal")), "🍽️")
        r["emoji"] = princ
        if note:
            r["astuce"] = note
        connus = set(regles.allergenes(r, cat_all))
        en_plus = sorted(cites(texte) - connus)
        if en_plus:  # cité dans les étapes mais absent de la liste : on déclare l'allergène par prudence
            r["allergenes_en_plus"] = en_plus
        if regles.proprietes(r, cat_all)["cacherout"] == "bassari":
            lait_remplace = any(f"au lieu de {nom.lower()}" in note for nom in REMPLACE_LAIT)
            if ("lait" in en_plus and not lait_remplace) or ("poisson" in en_plus and "sauce de poisson" not in note):
                rejets[mid] = "lait ou poisson cité dans les étapes d'un plat de viande"
                continue
        err = regles.erreurs_recette(r, cat_all, max_ingredients=30)
        if err or not etapes:
            rejets[mid] = "; ".join(err) or "pas d'étapes"
            continue
        cats = {cat_all[i["id"]]["cacherout"] for i in ings}
        if "bassari" in cats and any("poisson" in cat_all[i["id"]]["allergenes"] for i in ings):
            rejets[mid] = "viande et poisson ensemble (usage)"
            continue
        recettes.append((r, m))
        vus.add(mid)
    print(f"{len(recettes)} recettes valides, {len(rejets)} rejetées")
    for v, n in collections.Counter(re.sub(r"pour .*", "", v) for v in rejets.values()).most_common():
        print("  rejet ×", n, v[:110])
    if "--sans-photos" in sys.argv:
        print("contrôle seul")
        (ICI / "_apercu.json").write_text(json.dumps([r for r, _ in recettes], ensure_ascii=False))
        return
    # --- fichiers de données ---
    utilises = {i["id"] for r, _ in recettes for i in r["ingredients"]}
    cat_sortie = [f for i, f in nouveau_cat.items() if i in utilises]
    (DATA / "catalogue_import.json").write_text(
        json.dumps({"_note": "Ingrédients importés (scripts/import_mealdb). Prix FICTIFS.", "ingredients": cat_sortie},
                   ensure_ascii=False, indent=1), encoding="utf-8")  # fmt: skip
    chaines = {"shufersal": {}, "rami_levy": {}, "osher_ad": {}}
    for f in cat_sortie:
        for ch, p in prix_de(f).items():
            chaines[ch][f["id"]] = p
    (DATA / "prix_import.json").write_text(json.dumps({"fictif": True, "chaines": chaines}, indent=1), encoding="utf-8")
    (DATA / "recettes_import.json").write_text(
        json.dumps({"recettes": [r for r, _ in recettes]}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    # --- photos ---
    credits_f = PHOTOS / "credits.json"
    credits = json.loads(credits_f.read_text(encoding="utf-8")) if credits_f.exists() else {}
    with ThreadPoolExecutor(6) as pool:
        presentes = list(pool.map(telecharger, recettes))
    for (r, m), presente in zip(recettes, presentes, strict=True):
        if not presente:
            continue
        credits[r["id"]] = {
            "fichier": f"themealdb-{m['idMeal']}", "page": f"https://www.themealdb.com/meal/{m['idMeal']}",
            "auteur": "TheMealDB", "licence": "usage non commercial", "source": "themealdb",
            "url_licence": "https://www.themealdb.com/api.php", "refuses": [],
        }  # fmt: skip
    credits_f.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
    print("terminé :", len(recettes), "recettes,", len(cat_sortie), "nouveaux ingrédients")


if __name__ == "__main__":
    main()
