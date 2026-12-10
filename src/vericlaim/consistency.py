"""Auditeur de coherence: croise les preuves entre elles. Lit uniquement l'EvidenceStore."""
from . import config
from .store_utils import attr, by_id, to_date

CONTRADICTION = {"OUT_OF_PERIOD", "ESTIMATE_BEFORE_INCIDENT", "AMOUNT_MISMATCH"}


def audit(store):
    issues, codes, refs = [], [], {}

    def add(code, text, *evidence_ids):
        if code not in codes:
            codes.append(code)
            issues.append(text)
            refs[code] = [i for i in evidence_ids if by_id(store, i)]

    for e in store["evidences"]:
        a = e.get("attributes", {})
        if a.get("missing") == "repair_estimate":
            add("MISSING_ESTIMATE", "Devis de reparation absent ou inexploitable.", e["evidence_id"])
        if a.get("missing") == "damage_photo":
            add("MISSING_PHOTO", "Photo de dommage absente ou inexploitable.", e["evidence_id"])
        if "pipeline_issues" in a:
            add("ATTACHMENT_ISSUE", "Piece jointe non traitee: " + "; ".join(a["pipeline_issues"]), e["evidence_id"])

    inc = to_date(attr(store, "ev-form-incident-date", "incident_date"))
    start, end = to_date(attr(store, "ev-policy-period", "effective_from")), to_date(attr(store, "ev-policy-period", "effective_to"))
    if inc and start and end and not (start <= inc <= end):
        add("OUT_OF_PERIOD", f"Sinistre du {inc} hors periode de la police ({start} -> {end}).",
            "ev-form-incident-date", "ev-policy-period")

    est_date = to_date(attr(store, "ev-pdf-estimate-date", "estimate_date"))
    if inc and est_date and est_date < inc:
        add("ESTIMATE_BEFORE_INCIDENT", f"Devis date du {est_date}, anterieur au sinistre declare du {inc}.",
            "ev-pdf-estimate-date", "ev-form-incident-date")

    est, claimed = attr(store, "ev-pdf-estimate-amount", "amount_eur"), attr(store, "ev-form-claimed-amount", "claimed_amount_eur")
    if est and claimed:
        ratio = max(est, claimed) / min(est, claimed)
        if ratio > config.AMOUNT_RATIO_THRESHOLD:
            add("AMOUNT_MISMATCH", f"Montant declare ({claimed} EUR) different du devis ({est} EUR), rapport x{ratio:.1f}.",
                "ev-form-claimed-amount", "ev-pdf-estimate-amount")

    itype = attr(store, "ev-form-incident-type", "incident_type", "unknown")
    images = [e for e in store["evidences"] if e["source_type"] == "image"]
    if itype == "collision" and images and not any(e["attributes"].get("damage_visible") for e in images):
        add("NO_VISIBLE_DAMAGE", "Collision declaree mais aucune image ne montre de dommage.",
            *[e["evidence_id"] for e in images])
    if itype not in ("collision", "mechanical_failure"):
        add("UNKNOWN_EVENT_TYPE", f"Type de sinistre '{itype}' non couvert par les clauses du contrat fourni.",
            "ev-form-incident-type")

    if CONTRADICTION & set(codes):
        status = "inconsistent"
    elif codes:
        status = "ambiguous"
    else:
        status = "consistent"
    return {"status": status, "issues": issues, "issue_codes": codes, "issue_refs": refs}
