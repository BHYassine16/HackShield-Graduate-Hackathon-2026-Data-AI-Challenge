"""Agregateur de fraude: signaux ponderes explicites -> score (0-1). Un score n'est PAS une preuve de fraude."""
import re

from . import config
from .store_utils import attr, clause_ev, to_date

NARRATIVE_RE = re.compile(r"overnight|during the night|nuit|alleged|unwitnessed|sans temoin|inconnu", re.I)


def risk_level(score, unknown=False):
    score = round(score, 2)
    if unknown and score < config.RISK_HIGH_MIN:
        return "unknown"
    if score < config.RISK_LOW_MAX:
        return "low"
    return "high" if score >= config.RISK_HIGH_MIN else "medium"


def score_fraud(store):
    cons = store["consistency"]
    codes = set(cons.get("issue_codes", []))
    refs = cons.get("issue_refs", {})
    excl = clause_ev(store, kind="exclusion")
    if excl and excl["attributes"]["applies"]:
        return {"score": config.FRAUD_BASELINE, "risk_level": "low", "signal_codes": [], "signal_refs": {},
                "signals": ["Scoring de fraude limite: sinistre exclu par le contrat (aucun paiement), "
                            "ecarts documentaires eventuels signales en avertissement."]}
    hits = []  # (code, texte, evidences)

    def hit(code, text, *refs_):
        hits.append((code, text, list(refs_)))

    if "AMOUNT_MISMATCH" in codes:
        hit("AMOUNT_MISMATCH", "Ecart entre le montant declare et le devis.", *refs["AMOUNT_MISMATCH"])
        est, claimed = attr(store, "ev-pdf-estimate-amount", "amount_eur"), attr(store, "ev-form-claimed-amount", "claimed_amount_eur")
        if est and claimed and max(est, claimed) / min(est, claimed) > config.AMOUNT_INFLATED_RATIO:
            hit("AMOUNT_GROSSLY_INFLATED", f"Montant declare superieur a {config.AMOUNT_INFLATED_RATIO:g}x le devis.",
                *refs["AMOUNT_MISMATCH"])
    if "ESTIMATE_BEFORE_INCIDENT" in codes:
        hit("ESTIMATE_BEFORE_INCIDENT", "Devis date avant le sinistre declare.", *refs["ESTIMATE_BEFORE_INCIDENT"])
    if "NO_VISIBLE_DAMAGE" in codes:
        hit("NO_VISIBLE_DAMAGE", "Aucun dommage visible sur les images fournies.", *refs["NO_VISIBLE_DAMAGE"])
    if NARRATIVE_RE.search(attr(store, "ev-form-description", "description", "") or ""):
        hit("UNWITNESSED_NARRATIVE", "Description evoquant un incident nocturne ou non confirme.", "ev-form-description")
    claimed = attr(store, "ev-form-claimed-amount", "claimed_amount_eur") or 0
    if claimed > config.HIGH_AMOUNT_EUR:
        hit("HIGH_AMOUNT", f"Montant declare eleve (> {config.HIGH_AMOUNT_EUR} EUR).", "ev-form-claimed-amount")
    inc, start = to_date(attr(store, "ev-form-incident-date", "incident_date")), to_date(attr(store, "ev-policy-period", "effective_from"))
    if inc and start and 0 <= (inc - start).days <= config.NEW_POLICY_DAYS:
        hit("NEW_POLICY", f"Sinistre survenu moins de {config.NEW_POLICY_DAYS} jours apres le debut de la police.",
            "ev-form-incident-date", "ev-policy-period")

    score = min(1.0, config.FRAUD_BASELINE + sum(config.FRAUD_WEIGHTS[c] for c, _, _ in hits))
    signals = [f"[{c} +{config.FRAUD_WEIGHTS[c]:.2f}] {t}" for c, t, _ in hits]
    unknown = bool(codes & config.MISSING_CODES)
    return {"score": round(score, 2), "risk_level": risk_level(score, unknown),
            "signal_codes": [c for c, _, _ in hits], "signal_refs": {c: r for c, _, r in hits},
            "signals": signals or ["Aucun signal de fraude detecte."]}
