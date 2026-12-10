"""Arbitre AVEUGLE: n'accepte que le contenu de l'EvidenceStore (dict). Aucun acces fichier, reseau ou piece brute."""
from . import config
from .store_utils import attr, by_id, clause_ev


def _uniq(seq):
    return list(dict.fromkeys(seq))


def build_decision(store, decision, route, why, ev_ids, clause_ids=(), confidence=0.5, amount=0, warnings=()):
    clause_ids = _uniq(c for c in clause_ids if c)
    ev_ids = _uniq(list(ev_ids) + [clause_ev(store, c)["evidence_id"] for c in clause_ids if clause_ev(store, c)])
    fraud = store["fraud"]
    return {"claim_id": store["claim_id"], "decision": decision, "route": route,
            "fraud_score": fraud["score"], "fraud_risk": fraud.get("risk_level", "unknown"),
            "fraud_signals": list(fraud["signals"]), "eligible_amount_eur": amount,
            "citations": ev_ids + clause_ids, "evidence_citations": ev_ids, "clause_ids": clause_ids,
            "confidence": round(confidence, 2), "needs_human_review": route != "automatic",
            "explanation": why, "warnings": list(warnings)}


def _flat_refs(refs, codes):
    return _uniq(i for c in codes for i in refs.get(c, []))


def arbiter_decide(store):
    cons, fraud = store["consistency"], store["fraud"]
    codes, refs = set(cons.get("issue_codes", [])), cons.get("issue_refs", {})
    issues = list(cons.get("issues", []))

    def clause_applies(cid=None, kind=None):
        ev = clause_ev(store, cid, kind)
        return bool(ev and ev["attributes"].get("applies"))

    # 1) Exclusion contractuelle -> refus automatique (les ecarts documentaires restent en avertissement)
    excl = clause_ev(store, kind="exclusion")
    if excl and excl["attributes"]["applies"]:
        cid = excl["attributes"]["clause_id"]
        ev_ids = ["ev-form-incident-type", "ev-policy-coverage"]
        conf = min(by_id(store, i)["confidence"] for i in ev_ids + [excl["evidence_id"]])
        return build_decision(store, "not_covered", "automatic",
                              f"Garantie refusee au titre de la clause {cid}: {excl['claim']}", ev_ids, [cid], conf,
                              warnings=issues)

    # 2) Contradictions materielles ou score eleve -> revue fraude, sans accusation
    if (codes & config.FRAUD_REVIEW_CODES) or fraud["score"] >= config.FRAUD_REVIEW_THRESHOLD:
        sig_refs = _flat_refs(fraud.get("signal_refs", {}), fraud.get("signal_refs", {}).keys())
        iss_refs = _flat_refs(refs, codes & config.FRAUD_REVIEW_CODES)
        return build_decision(
            store, "undetermined", "fraud_review",
            "Incoherences ou signaux de risque detectes; verification humaine requise. Aucune conclusion de fraude "
            "n'est portee automatiquement. Elements: " + " | ".join(issues + fraud["signals"]),
            sig_refs + iss_refs or ["ev-form-incident-date"], ["C-04", "C-01"],
            min(0.95, 0.55 + 0.4 * fraud["score"]))

    # 3) Hors periode de garantie
    if "OUT_OF_PERIOD" in codes:
        return build_decision(store, "undetermined", "human_review",
                              "Date de sinistre hors periode de la police; la condition de la clause C-01 n'est pas remplie, "
                              "decision reservee a un gestionnaire.", _flat_refs(refs, ["OUT_OF_PERIOD"]), ["C-01"], 0.8)

    # 4) Piece manquante / piece non exploitable -> revue humaine (C-03: ne prouve pas la fraude)
    gaps = codes & (config.MISSING_CODES | {"ATTACHMENT_ISSUE"})
    if gaps:
        return build_decision(store, "undetermined", "human_review",
                              "Piece justificative manquante ou inexploitable (" + "; ".join(i for i in issues) +
                              "). Une piece manquante ne prouve pas une fraude: revue humaine requise (C-03).",
                              _flat_refs(refs, gaps), ["C-03"], 0.8)

    # 5) Ambiguites (aucun dommage visible, type d'evenement non couvert)
    if codes & {"NO_VISIBLE_DAMAGE", "UNKNOWN_EVENT_TYPE"}:
        return build_decision(store, "undetermined", "human_review",
                              "Ambiguite necessitant un gestionnaire: " + " ".join(issues),
                              _flat_refs(refs, codes & {"NO_VISIBLE_DAMAGE", "UNKNOWN_EVENT_TYPE"}) or ["ev-form-incident-type"],
                              ["C-01"] if "NO_VISIBLE_DAMAGE" in codes else [], 0.7)

    # 6) Chemin "couvert": C-01 + C-05
    est, ded = by_id(store, "ev-pdf-estimate-amount"), by_id(store, "ev-policy-deductible")
    if not clause_applies(kind="coverage"):
        return build_decision(store, "undetermined", "human_review",
                              "Les conditions de la clause C-01 (garantie collision, periode) ne sont pas etablies; "
                              "decision reservee a un gestionnaire.", ["ev-policy-coverage", "ev-form-incident-type"], ["C-01"], 0.7)
    if not (est and ded):
        return build_decision(store, "undetermined", "human_review", "Donnees insuffisantes pour calculer le montant.",
                              ["ev-form-incident-type"], ["C-01"], 0.4)
    amount = max(0, est["attributes"]["amount_eur"] - ded["attributes"]["deductible_eur"])
    ev_ids = ["ev-form-incident-date", est["evidence_id"], ded["evidence_id"]] + \
             [e["evidence_id"] for e in store["evidences"] if e["source_type"] == "image" and e["attributes"].get("damage_visible")]
    conf = min(by_id(store, i)["confidence"] for i in ev_ids + [clause_ev(store, "C-01")["evidence_id"]])
    if conf < config.MIN_CONFIDENCE:
        return build_decision(store, "undetermined", "human_review", "Confiance d'extraction insuffisante.", ev_ids, ["C-01"], conf)
    if amount > config.AUTO_APPROVAL_LIMIT_EUR:
        return build_decision(store, "undetermined", "human_review",
                              f"Montant eligible ({amount} EUR) superieur au plafond de decision automatique "
                              f"({config.AUTO_APPROVAL_LIMIT_EUR} EUR): validation humaine.", ev_ids, ["C-01", "C-05"], conf)
    return build_decision(store, "covered", "automatic",
                          f"Collision couverte (C-01). Montant eligible: devis {est['attributes']['amount_eur']} EUR "
                          f"moins franchise {ded['attributes']['deductible_eur']} EUR = {amount} EUR (C-05).",
                          ev_ids, ["C-01", "C-05"], conf, amount)
