"""Projet de lettre genere a partir de la decision seule (jamais d'accusation de fraude)."""

SIGN = "\nCordialement,\nService Sinistres Auto (projet de lettre genere automatiquement - a valider)"


def draft_letter(decision):
    cid, cites = decision["claim_id"], ", ".join(decision["clause_ids"]) or "n/a"
    d, r = decision["decision"], decision["route"]
    if d == "covered":
        body = (f"Votre declaration est acceptee au titre de la garantie collision (clauses {cites}). "
                f"Le montant pris en charge est de {decision['eligible_amount_eur']} EUR, apres deduction de la franchise.")
    elif d == "not_covered":
        body = (f"Apres examen, ce sinistre n'entre pas dans les garanties de votre contrat (clauses {cites}). "
                "Vous pouvez demander un reexamen en fournissant tout element complementaire.")
    elif r == "fraud_review":
        body = ("Votre dossier necessite des verifications complementaires avant toute decision. "
                "Un gestionnaire vous contactera pour confirmer certains elements de votre declaration.")
    else:
        body = (f"Votre dossier est transmis a un gestionnaire pour examen (clauses {cites}). "
                "Des pieces ou precisions complementaires pourront vous etre demandees.")
    return f"Objet: dossier {cid}\n\nMadame, Monsieur,\n\n{body}\n{SIGN}\n"
