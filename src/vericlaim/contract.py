"""Raisonneur contrat: recuperation lexicale des clauses + regles d'applicabilite. Ecrit des preuves 'contract'."""
import re

from . import config
from .store_utils import attr, clause_ev, make_ev, to_date

CLAUSE_RE = re.compile(r"## Clause (C-\d+) - (.+?)\n\n(.+?)(?=\n## Clause|\Z)", re.S)
TOKEN = re.compile(r"[a-z]{4,}")


def parse_clauses(markdown):
    return [{"id": m.group(1), "title": m.group(2).strip(), "text": " ".join(m.group(3).split())}
            for m in CLAUSE_RE.finditer(markdown)]


def clause_kind(c):
    t = c["title"].lower()
    if "mechanical" in t or "exclu" in c["text"].lower():
        return "exclusion"
    if "deductible" in t:
        return "deductible"
    if "fraud" in t:
        return "fraud_review"
    if "evidence" in t:
        return "evidence_requirement"
    return "coverage"


def _score(query, text):
    q, c = set(TOKEN.findall(query.lower())), set(TOKEN.findall(text.lower()))
    return round(len(q & c) / len(c), 3) if c else 0.0


def _in_period(store):
    start, end = to_date(attr(store, "ev-policy-period", "effective_from")), to_date(attr(store, "ev-policy-period", "effective_to"))
    inc = to_date(attr(store, "ev-form-incident-date", "incident_date"))
    if not (start and end and inc):
        return True, "periode de police inconnue (non verifiee)" if not (start and end) else ""
    return start <= inc <= end, ""


def retrieve_clauses(store, clauses):
    """Ajoute une preuve par clause avec son applicabilite (C-04 est completee plus tard)."""
    itype = attr(store, "ev-form-incident-type", "incident_type", "unknown")
    coverage = attr(store, "ev-policy-coverage", "coverage", [])
    query = f"{itype.replace('_', ' ')} {attr(store, 'ev-form-description', 'description', '')}"
    missing = any("missing" in e.get("attributes", {}) for e in store["evidences"])
    ok_period, _ = _in_period(store)
    coverage_applies = itype == "collision" and "collision_damage" in coverage and ok_period
    for c in clauses:
        kind = clause_kind(c)
        if kind == "coverage":
            applies = coverage_applies
            why = ("sinistre collision, garantie collision_damage active, date dans la periode" if applies else
                   "garantie collision non applicable (type, garantie ou periode)")
        elif kind == "exclusion":
            applies = itype == "mechanical_failure"
            why = "panne mecanique sans collision assuree" if applies else "pas de panne mecanique declaree"
        elif kind == "evidence_requirement":
            applies = missing
            why = "piece justificative manquante" if applies else "pieces justificatives presentes"
        elif kind == "deductible":
            applies = coverage_applies
            why = "franchise a deduire si le sinistre est accepte"
        else:
            applies, why = False, "pas de contradiction materielle (a reevaluer apres audit)"
        store["evidences"].append(make_ev(
            f"ev-contract-{c['id'].lower()}", "contract", f"auto-policy-synthetic.md#{c['id']}",
            f"{c['id']} ({c['title']}): {c['text']}", 0.95,
            clause_id=c["id"], title=c["title"], kind=kind, applies=applies, reason=why,
            retrieval_score=_score(query, c["text"])))
    return store


def refresh_fraud_clause(store):
    """Apres audit + fraude: la clause de revue fraude s'applique si contradiction materielle ou score eleve."""
    ev = clause_ev(store, kind="fraud_review")
    if not ev:
        return store
    codes = set(store["consistency"].get("issue_codes", []))
    triggered = bool(codes & config.FRAUD_REVIEW_CODES) or store["fraud"]["score"] >= config.FRAUD_REVIEW_THRESHOLD
    if clause_ev(store, kind="exclusion") and clause_ev(store, kind="exclusion")["attributes"]["applies"]:
        triggered = False
    ev["attributes"]["applies"] = triggered
    ev["attributes"]["reason"] = ("contradictions materielles ou score au-dessus du seuil" if triggered
                                  else "aucune contradiction materielle")
    return store
