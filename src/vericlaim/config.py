"""Seuils et poids. Tous les parametres du systeme sont ici (aucun secret)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = Path(os.environ.get("VERICLAIM_OUTPUT_DIR", ROOT / "outputs"))

FRAUD_REVIEW_THRESHOLD = 0.5      # score >= seuil -> revue fraude
MIN_CONFIDENCE = 0.6              # confiance minimale d'une preuve citee
AUTO_APPROVAL_LIMIT_EUR = 5000    # au-dela, un humain valide (hypothese equipe, non issue du contrat)

AMOUNT_RATIO_THRESHOLD = 1.5      # ecart declare / devis
AMOUNT_INFLATED_RATIO = 3.0
HIGH_AMOUNT_EUR = 5000
NEW_POLICY_DAYS = 90

FRAUD_BASELINE = 0.05
FRAUD_WEIGHTS = {
    "AMOUNT_MISMATCH": 0.25,
    "AMOUNT_GROSSLY_INFLATED": 0.15,
    "ESTIMATE_BEFORE_INCIDENT": 0.25,
    "NO_VISIBLE_DAMAGE": 0.15,
    "UNWITNESSED_NARRATIVE": 0.10,
    "NEW_POLICY": 0.10,
    "HIGH_AMOUNT": 0.05,
}
RISK_LOW_MAX = 0.2    # score < 0.2 -> low
RISK_HIGH_MIN = 0.6   # score >= 0.6 -> high

# Contradictions materielles (clause C-04) -> revue fraude
FRAUD_REVIEW_CODES = {"AMOUNT_MISMATCH", "ESTIMATE_BEFORE_INCIDENT"}
MISSING_CODES = {"MISSING_ESTIMATE", "MISSING_PHOTO"}
