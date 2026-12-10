"""Agent document : devis de reparation (.txt ou .pdf) -> preuves (regex deterministes)."""
import re

from ..errors import ExtractionError, InvalidInputError, LowQualityError
from ..store_utils import make_ev

AMOUNT_RE = re.compile(r"Montant total TTC\s*:\s*([\d\s.,]+?)\s*EUR", re.I)
DATE_RE = re.compile(r"Date du devis\s*:\s*(\d{4}-\d{2}-\d{2})", re.I)


def _read_text(path):
    if not path.exists():
        raise InvalidInputError(f"Fichier introuvable: {path.name}")
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
            return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(path)).pages)
        except ImportError:
            raise ExtractionError("pypdf non installe: lecture PDF impossible.")
        except Exception as e:
            raise LowQualityError(f"PDF illisible ({path.name}): {e}")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise LowQualityError(f"Document illisible (encodage invalide): {path.name}")


def extract_estimate(att):
    path = att["path"]
    text = _read_text(path)
    if not text.strip():
        raise LowQualityError(f"Document vide: {path.name}")
    m = AMOUNT_RE.search(text)
    if not m:
        raise ExtractionError(f"Montant total TTC introuvable dans {path.name}")
    try:
        amount = float(m.group(1).replace(" ", "").replace(",", "."))
    except ValueError:
        raise ExtractionError(f"Montant illisible dans {path.name}: {m.group(1)!r}")
    amount = int(amount) if amount == int(amount) else amount
    evs = [make_ev("ev-pdf-estimate-amount", "pdf", f"{path.name}#Montant total TTC",
                   f"Le devis de reparation indique un montant de {amount} EUR TTC.", 0.99, amount_eur=amount)]
    d = DATE_RE.search(text)
    if d:
        evs.append(make_ev("ev-pdf-estimate-date", "pdf", f"{path.name}#Date du devis",
                           f"Le devis est date du {d.group(1)}.", 0.95, estimate_date=d.group(1)))
    return evs
