"""Agent formulaire : declaration + police -> preuves."""
from ..store_utils import make_ev


def extract_form(claim):
    pol = claim["policy"]
    ref = f"claim#{claim['claim_id']}"
    evs = [
        make_ev("ev-form-incident-date", "form", f"{ref}/incident/date",
                f"La date du sinistre declaree est le {claim['incident_date']}.", 1.0,
                incident_date=claim["incident_date"]),
        make_ev("ev-form-incident-type", "form", f"{ref}/incident/type",
                f"Le type de sinistre {'declare' if claim['type_explicit'] else 'deduit de la description'} "
                f"est: {claim['incident_type']}.", 1.0 if claim["type_explicit"] else 0.7,
                incident_type=claim["incident_type"]),
        make_ev("ev-form-claimed-amount", "form", f"{ref}/estimated_amount_eur",
                f"Le montant estime declare est de {claim['claimed_amount_eur']} EUR.", 1.0,
                claimed_amount_eur=claim["claimed_amount_eur"]),
        make_ev("ev-form-description", "form", f"{ref}/incident/description",
                f"Description declaree: {claim['description'] or '(vide)'}", 1.0,
                description=claim["description"]),
        make_ev("ev-policy-coverage", "contract", f"{pol['policy_id']}#coverage",
                f"La police {pol['policy_id']} couvre: {', '.join(pol['coverage'])}.", 0.95,
                policy_id=pol["policy_id"], coverage=pol["coverage"]),
        make_ev("ev-policy-deductible", "contract", f"{pol['policy_id']}#deductible_eur",
                f"La franchise de la police est de {pol['deductible_eur']} EUR.", 0.95,
                deductible_eur=pol["deductible_eur"]),
    ]
    if pol.get("effective_from") and pol.get("effective_to"):
        evs.append(make_ev("ev-policy-period", "contract", f"{pol['policy_id']}#effective",
                           f"La police est valide du {pol['effective_from']} au {pol['effective_to']}.", 0.95,
                           effective_from=pol["effective_from"], effective_to=pol["effective_to"]))
    return evs
