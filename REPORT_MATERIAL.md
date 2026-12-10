# Matériau pour le rapport PDF (NEUVEX) - chiffres issus de `python -m vericlaim.evaluate`

## Résultats
| Split | n | Décision | Route | Label risque | Revue humaine | Précision auto | Citations invalides | Montant exact |
|---|---|---|---|---|---|---|---|---|
| dev (4 fournis) | 4 | 100 % | 100 % | 100 % | 50 % | 100 % | 0 % | 100 % |
| hold-out | 19 | 100 % | 100 % | 100 % | 73.7 % | 100 % | 0 % | 100 % |
Fraude (positif = route fraud_review) : dev TP1/FP0/FN0/TN3 ; hold-out TP2/FP0/FN0/TN17. Latence moyenne ~1 ms, p95 ~1.2 ms, coût estimé 0 EUR (pas de LLM).
Taux d'échec par agent : image 5.6 %, pdf 5.3 %, validation 8.7 % (cas perturbés volontairement), autres 0 %.

## Protocole honnête (à écrire tel quel)
- 4 cas dev fournis ; 19 cas hold-out écrits par l'équipe (`tools/make_holdout.py`) contenant 8 perturbations : pièce absente, devis illisible, SVG malformé, type de fichier non supporté, date hors période, police inconnue, date manquante, type d'événement non couvert.
- **Corrections après le 1er run du hold-out** (à déclarer) : H03 (erreur de calcul de mon label -> cas remplacé par 250 EUR pour tester « sous franchise »), H15 (image oubliée dans le cas), H17 (convention : montant éligible = 0 en revue humaine). Aucune règle de fraude n'a été modifiée après observation.
- **Limite majeure** : même auteur pour règles et étiquettes ; 3 positifs « fraude » au total -> précision/rappel non significatifs statistiquement.

## Exemples à discuter
- Correct : 001 (couvert 1850-300), 003 (6 signaux, score 0.85, revue fraude, lettre sans accusation), 004 (C-02).
- Choix discutable : 004 reçoit un avertissement (montant 3100 vs devis 1850, devis antérieur) mais le score de fraude est volontairement limité car le sinistre est exclu (aucun paiement) ; le même devis est réutilisé dans les cas fournis, ce qui crée des écarts artificiels.
- Faux négatif potentiel : H10 (déclaré 2700 vs devis 2000, x1.35 < seuil 1.5) accepté automatiquement.
- Limite métier : plafond 5000 EUR et poids des signaux sont des hypothèses non issues du contrat.

## Limites
Images raster (VehiDE) non analysées (pas de modèle de vision) ; l'image n'est pas recoupée avec la zone décrite ; devis au format texte/regex ; contrat = 5 clauses synthétiques ; score non calibré (pas de labels réels) ; aucune persistance/Langfuse.
Améliorations : modèle de vision sur VehiDE, extraction LLM avec repli règles, calibration du score, historique de sinistres, interface de revue.
