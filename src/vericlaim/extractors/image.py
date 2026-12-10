"""Agent image. Images SVG synthetiques: analyse deterministe (zone rouge = dommage + legende).
Les images raster (VehiDE) exigent un modele de vision: non configure -> echec explicite et revue humaine."""
import re
import xml.etree.ElementTree as ET

from ..errors import ExtractionError, InvalidInputError, LowQualityError
from ..store_utils import make_ev

NS = "{http://www.w3.org/2000/svg}"


def _is_red(color):
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", (color or "").strip())
    if not m:
        return False
    r, g, b = (int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    return r > 180 and g < 110 and b < 110


def extract_image(att):
    path = att["path"]
    if not path.exists():
        raise InvalidInputError(f"Fichier introuvable: {path.name}")
    if path.suffix.lower() != ".svg":
        raise ExtractionError(f"{path.name}: image raster, modele de vision non configure.")
    try:
        root = ET.fromstring(path.read_text(encoding="utf-8"))
    except (ET.ParseError, UnicodeDecodeError) as e:
        raise LowQualityError(f"Image illisible ({path.name}): {e}")
    texts = [t.text.strip() for t in root.iter(f"{NS}text") if t.text]
    title = next((t.text for t in root.iter(f"{NS}title") if t.text), "")
    desc = next((t.text for t in root.iter(f"{NS}desc") if t.text), "")
    if not (texts or title or desc):
        raise LowQualityError(f"Image sans contenu exploitable: {path.name}")
    red = any(_is_red(el.get("fill")) for el in root.iter())
    no_damage_text = any("aucun dommage" in t.lower() or "sans dommage" in t.lower() for t in texts + [title, desc])
    damage = red and not no_damage_text
    zone = ""
    for t in texts:
        m = re.search(r"zone a analyser\s*:\s*(.+)", t, re.I)
        if m:
            zone = m.group(1).strip()
        elif ":" in t and not zone and "aucun dommage" in t.lower():
            zone = t.split(":")[0].strip().lower()
    zone = zone or title.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", path.stem.lower().replace("damage-", "")).strip("-")
    if damage:
        return [make_ev(f"ev-image-{slug}-damage", "image", f"{path.name}#damage-region",
                        f"L'image montre un dommage visible: {zone}.", 0.9,
                        zone=zone, severity="moderate", damage_visible=True)]
    return [make_ev(f"ev-image-{slug}-clear", "image", f"{path.name}#overview",
                    f"L'image ne montre pas de dommage notable ({zone}).", 0.87,
                    zone=zone, severity="none", damage_visible=False)]
