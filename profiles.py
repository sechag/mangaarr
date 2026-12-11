"""
profiles.py — Tags de qualité et filtres de releases

Gère :
  - Tags/groupes de release avec scores (Paprika+ > NEO RIP-Club > ...)
  - detect_tag()       : identifie le groupe depuis un nom de fichier
  - is_better_than()   : compare deux tags par leur score
  - passes_filters()   : vérifie must_contain / must_not_contain
  - matches_filter()   : recherche mot entier (word boundary) insensible à la casse
"""
import re, unicodedata, config

def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))

def get_tags() -> list:
    """Retourne la liste [{name, score}] triée par score décroissant."""
    tags = config.get("profiles", {}).get("tags", config.DEFAULTS["profiles"]["tags"])
    return sorted(tags, key=lambda t: t["score"], reverse=True)

def set_tags(tags: list):
    cfg = config.load()
    cfg["profiles"]["tags"] = tags
    config.save(cfg)

def get_tag_score(tag: str) -> int:
    for t in get_tags():
        if t["name"] == tag:
            return t["score"]
    return 0

def detect_tag(filename: str) -> str:
    """
    Détecte le tag/mot clé de release dans un nom de fichier.
    Teste d'abord les tags configurés par l'utilisateur (config),
    puis se rabat sur KNOWN_TAGS si aucun tag configuré ne matche.
    Retourne "Notag" si aucun tag reconnu.
    """
    text = normalize(filename).lower()
    text = re.sub(r"[\(\)\[\]]", " ", text)

    # Priorité absolue : Paprika+ (contient +, doit être testé avant Paprika)
    if re.search(r"(?<![a-z0-9])paprika\+(?![a-z0-9])", text) or "paprika+" in text:
        return "Paprika+"

    # Teste les tags configurés par l'utilisateur
    user_tags = get_tags()
    for t in user_tags:
        tag = t["name"]
        if tag in ("Notag", "Paprika+"):
            continue
        tag_norm = normalize(tag).lower()
        if re.search(rf"(?<![a-z0-9]){re.escape(tag_norm)}(?![a-z0-9])", text):
            return _resolve_neo(tag, text)

    # Fallback : teste les tags connus (KNOWN_TAGS + tags ajoutés par l'utilisateur)
    for tag in config.get_known_tags():
        if tag in ("Notag", "Paprika+"):
            continue
        # Normalise le tag pour la comparaison
        tag_norm = normalize(tag).lower()
        if re.search(rf"(?<![a-z0-9]){re.escape(tag_norm)}(?![a-z0-9])", text):
            return _resolve_neo(tag, text)

    return "Notag"


_TOME_ZONE = re.compile(
    r"(?:[.\-_\s]t\d{1,3}(?![a-z0-9])|\btome[.\-_\s]*\d{1,3}\b|\bvol(?:ume)?[.\-_\s]*\d{1,3}\b)")


def detect_tags(filename: str) -> list:
    """
    Détecte TOUS les tags de release présents dans un nom de fichier
    (ex. "…eBook-TONER-Paprika.cbz" -> ["TONER", "Paprika"]), dans l'ordre
    où ils apparaissent dans le nom. Le tag principal retourné par detect_tag()
    (celui utilisé pour les scores) en fait toujours partie.
    Avant le numéro de tome (le titre), seuls les tags entre crochets ou
    parenthèses sont retenus, pour ne pas confondre un mot du titre
    (« Lisa », « Ip Man »…) avec un tag ; après le tome, tout tag connu compte.
    Retourne [] si aucun tag reconnu.
    """
    primary = detect_tag(filename)
    if primary == "Notag":
        return []

    raw = normalize(filename).lower()
    text = re.sub(r"[\(\)\[\]]", " ", raw)           # même longueur que raw
    m = _TOME_ZONE.search(text)
    zone_start = m.end() if m else 0
    groups = [g.span() for g in re.finditer(r"[\[\(][^\]\)]*[\]\)]", raw)]
    in_group = lambda pos: any(a <= pos < b for a, b in groups)

    names = [t["name"] for t in get_tags()] + list(config.get_known_tags())
    found = []   # (start, end, tag canonique)
    seen = set()
    for tag in names:
        if tag == "Notag" or tag.lower() in seen:
            continue
        seen.add(tag.lower())
        tag_norm = normalize(tag).lower()
        for mm in re.finditer(rf"(?<![a-z0-9]){re.escape(tag_norm)}(?![a-z0-9])", text):
            if mm.start() >= zone_start or in_group(mm.start()):
                found.append((mm.start(), mm.end(), _resolve_neo(tag, text)))
                break

    # Retire les tags inclus dans un tag plus long (Paprika dans Paprika+,
    # RIP-Club dans NEO.RIP-Club…)
    found = [f for f in found
             if not any(o is not f and o[0] <= f[0] and f[1] <= o[1] and (o[1] - o[0]) > (f[1] - f[0])
                        for o in found)]
    found.sort(key=lambda f: f[0])

    # Le tag principal est toujours conservé, même s'il est hors de la zone
    # après le tome (position cherchée dans tout le nom)
    if primary.lower() not in [f[2].lower() for f in found]:
        pn = normalize(primary).lower()
        mp = re.search(rf"(?<![a-z0-9]){re.escape(pn)}(?![a-z0-9])", text)
        found.append((mp.start() if mp else 0, mp.end() if mp else 0, primary))
        found.sort(key=lambda f: f[0])

    out = []
    for _, _, tag in found:
        if tag.lower() not in [t.lower() for t in out]:
            out.append(tag)
    return out


def tags_label(filename: str, fallback_tag: str = "") -> str:
    """
    Texte du tag à écrire dans le nom de fichier : "TONER-Paprika" s'il y a
    deux tags, "Paprika" s'il n'y en a qu'un, sinon fallback_tag ou "Notag".
    """
    tags = detect_tags(filename)
    if tags:
        return "-".join(tags)
    return fallback_tag or "Notag"


def detect_tags_from_cbz(filepath: str) -> list:
    """Comme detect_tag_from_cbz, mais retourne tous les tags trouvés."""
    import zipfile
    try:
        with zipfile.ZipFile(filepath, "r") as zf:
            dirs = set()
            for name in zf.namelist():
                parts = name.replace("\\", "/").split("/")
                if len(parts) >= 2:
                    dirs.add(parts[0])
        best = []
        for d in sorted(dirs):
            tags = detect_tags(d)
            if len(tags) > len(best):
                best = tags
        return best
    except Exception:
        return []


def detect_tag_from_cbz(filepath: str) -> str:
    """
    Ouvre un CBZ (ZIP) et cherche un tag connu dans les noms de dossiers internes.
    Utile quand le nom de fichier ne contient pas de tag.
    Retourne "Notag" si rien trouvé.
    """
    import zipfile
    try:
        with zipfile.ZipFile(filepath, "r") as zf:
            dirs = set()
            for name in zf.namelist():
                parts = name.replace("\\", "/").split("/")
                # Prend les noms de dossiers (au moins 2 segments = dossier + fichier)
                if len(parts) >= 2:
                    dirs.add(parts[0])
            for d in dirs:
                tag = detect_tag(d)
                if tag != "Notag":
                    return tag
    except Exception:
        pass
    return "Notag"


def _resolve_neo(tag: str, text: str) -> str:
    """Résout RIP-Club -> NEO RIP-Club si 'neo' est présent dans le texte."""
    if tag == "RIP-Club" and "neo" in text:
        return "NEO RIP-Club"
    # Normalise aussi NEO.RIP-Club et Neo Rip-Club -> NEO RIP-Club
    if tag in ("NEO.RIP-Club", "Neo Rip-Club"):
        return "NEO RIP-Club"
    return tag

def is_better_than(new_tag: str, existing_tag: str) -> bool:
    return get_tag_score(new_tag) > get_tag_score(existing_tag)


def _clean_for_filter(text: str) -> str:
    """
    Nettoie un texte pour la comparaison des filtres must_contain / must_not_contain.
    Supprime : accents, parenthèses, crochets, ponctuation → ne garde que alphanum + espaces.
    Exemples :
      "[Scantrads]"  → "scantrads"
      "(Paprika+)"   → "paprika "
      "NEO RIP-Club" → "neo rip club"
    """
    import unicodedata, re
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    return re.sub(r" +", " ", text).strip()


def matches_filter(filename: str, keywords: list) -> bool:
    """
    Vérifie si le filename contient AU MOINS UN des mots clés.
    - Comparaison insensible à la casse et aux caractères spéciaux
    - Le mot clé doit correspondre à un MOT ENTIER (word boundary)
      pour éviter que "eng" bloque "Revenging"
    """
    import re as _re
    fn_clean = _clean_for_filter(filename)
    for kw in keywords:
        kw_clean = _clean_for_filter(kw).strip()
        if not kw_clean:
            continue
        # Word boundary : le mot clé ne doit pas être collé à une lettre/chiffre
        pattern = r"(?<![a-z0-9])" + _re.escape(kw_clean) + r"(?![a-z0-9])"
        if _re.search(pattern, fn_clean):
            return True
    return False


def passes_filters(filename: str) -> tuple[bool, str]:
    """
    Vérifie qu'un fichier passe les filtres must_contain et must_not_contain.
    Retourne (ok: bool, raison: str).
    """
    must_not = get_must_not_contain()
    if must_not and matches_filter(filename, must_not):
        matched = next(
            (kw for kw in must_not if _clean_for_filter(kw) in _clean_for_filter(filename)),
            "?"
        )
        return False, f"contient '{matched}' (interdit)"

    must = get_must_contain()
    if must and not matches_filter(filename, must):
        return False, "ne contient aucun mot clé requis"

    return True, ""

# Must contain / must not contain
def get_must_contain() -> list:
    return config.get("profiles", {}).get("must_contain", [])

def get_must_not_contain() -> list:
    return config.get("profiles", {}).get("must_not_contain", [])

def set_must_contain(lst: list):
    cfg = config.load()
    cfg["profiles"]["must_contain"] = lst
    config.save(cfg)

def set_must_not_contain(lst: list):
    cfg = config.load()
    cfg["profiles"]["must_not_contain"] = lst
    config.save(cfg)

# Compatibilité ancienne API (priorité par ordre)
def get_priority_list() -> list:
    return [t["name"] for t in get_tags()]

def set_priority_list(ordered: list):
    existing = {t["name"]: t["score"] for t in get_tags()}
    new_tags = []
    total = len(ordered)
    for i, name in enumerate(ordered):
        score = existing.get(name, total - i)
        new_tags.append({"name": name, "score": score})
    set_tags(new_tags)
