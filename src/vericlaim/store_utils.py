"""Acces en lecture seule a l'EvidenceStore (utilise par tous les agents en aval)."""
from datetime import date


def by_id(store, evidence_id):
    for ev in store["evidences"]:
        if ev["evidence_id"] == evidence_id:
            return ev
    return None


def attr(store, evidence_id, key, default=None):
    ev = by_id(store, evidence_id)
    return (ev or {}).get("attributes", {}).get(key, default)


def clause_ev(store, clause_id=None, kind=None):
    for ev in store["evidences"]:
        a = ev.get("attributes", {})
        if ev["source_type"] == "contract" and "clause_id" in a:
            if (clause_id is None or a["clause_id"] == clause_id) and (kind is None or a.get("kind") == kind):
                return ev
    return None


def to_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def make_ev(evidence_id, source_type, source_ref, claim, confidence, **attributes):
    return {"evidence_id": evidence_id, "source_type": source_type, "source_ref": source_ref,
            "claim": claim, "confidence": confidence, "attributes": attributes}
