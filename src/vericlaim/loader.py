"""Chargement et normalisation d'un dossier (deux formats supportes : claims.json et claim.json)."""
import json
import re
from pathlib import Path

from .errors import InvalidInputError
from .store_utils import to_date

IMAGE_EXT = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
DOC_EXT = {".txt", ".pdf"}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def infer_incident_type(description: str) -> str:
    t = (description or "").lower()
    if re.search(r"mecani|mechanic|engine|moteur|panne|breakdown", t):
        return "mechanical_failure"
    if re.search(r"collision|choc|impact|crash|accident|heurt", t):
        return "collision"
    return "unknown"


def _coverage_list(cov):
    if isinstance(cov, list):
        return cov
    return ["collision_damage"] if "collision" in str(cov).lower() else [str(cov)]


def normalize_claim(raw, base_dir, policies):
    """Valide et normalise. Leve InvalidInputError (etat invalid_input) si le dossier est inutilisable."""
    if not isinstance(raw, dict):
        raise InvalidInputError("Le dossier n'est pas un objet JSON.")
    claim_id = raw.get("claim_id")
    if not claim_id or not isinstance(claim_id, str):
        raise InvalidInputError("claim_id manquant.")
    inc = raw.get("incident")
    if not isinstance(inc, dict):
        raise InvalidInputError("Bloc 'incident' manquant.")
    inc_date = to_date(inc.get("date"))
    if inc_date is None:
        raise InvalidInputError("incident.date manquante ou invalide (format ISO AAAA-MM-JJ attendu).")
    amount = raw.get("estimated_amount_eur", inc.get("estimated_amount_eur"))
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
        raise InvalidInputError("Montant estime manquant ou invalide.")

    description = inc.get("description") or ""
    itype, explicit = inc.get("type"), bool(inc.get("type"))
    if not itype:
        itype = infer_incident_type(description)

    inline = raw.get("policy") if isinstance(raw.get("policy"), dict) else {}
    pid = raw.get("policy_id") or inline.get("policy_id")
    if not pid:
        raise InvalidInputError("Reference de police manquante.")
    known = {p["policy_id"]: p for p in policies}
    if pid in known:
        p = known[pid]
        policy = {"policy_id": pid, "coverage": p["coverage"], "deductible_eur": p["deductible_eur"],
                  "effective_from": p.get("effective_from"), "effective_to": p.get("effective_to"),
                  "source": "policies.json"}
    elif inline.get("deductible_eur") is not None and inline.get("coverage"):
        policy = {"policy_id": pid, "coverage": _coverage_list(inline["coverage"]),
                  "deductible_eur": inline["deductible_eur"], "effective_from": None,
                  "effective_to": None, "source": "claim.json (police en ligne)"}
    else:
        raise InvalidInputError(f"Police inconnue: {pid}.")

    attachments = []
    for att in raw.get("attachments") or []:
        path, declared = (att, None) if isinstance(att, str) else (att.get("path"), att.get("type"))
        if not path:
            raise InvalidInputError("Piece jointe sans chemin.")
        p = (Path(base_dir) / path)
        ext = p.suffix.lower()
        kind = "image" if ext in IMAGE_EXT else "pdf" if ext in DOC_EXT else "unsupported"
        attachments.append({"type": kind, "declared_type": declared, "path": p, "name": p.name})

    return {"claim_id": claim_id, "incident_date": inc_date.isoformat(), "incident_type": itype,
            "type_explicit": explicit, "description": description, "claimed_amount_eur": amount,
            "policy": policy, "attachments": attachments}
