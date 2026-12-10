"""Genere le jeu de test separe (hold-out) et les perturbations: data/holdout/. Les etiquettes sont ecrites AVANT
d'observer les sorties du systeme (a partir du contrat et du bon sens metier), puis figees."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "holdout"
(OUT / "docs").mkdir(parents=True, exist_ok=True)
shutil.copy(ROOT / "data/synthetic-dataset/policies.json", OUT / "policies.json")

LEFT, FRONT, REAR = ("../sample-claim/damage-left-side.svg", "../sample-claim/damage-front-bumper.svg",
                     "../sample-claim/damage-rear-view.svg")


def est(name, amount, date):
    p = OUT / "docs" / f"{name}.txt"
    p.write_text(f"DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION\nReference: {name}\nVehicule: modele fictif VC-01\n"
                 f"Montant total TTC: {amount} EUR\nDate du devis: {date}\n", encoding="utf-8")
    return f"docs/{name}.txt"


(OUT / "docs" / "est-corrupt.txt").write_bytes(b"\xff\xfe\x00\xd8\x9a\xff garbage \xc3\x28")
(OUT / "docs" / "broken.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'><title>x</title><text>", encoding="utf-8")
(OUT / "docs" / "scan.exe").write_bytes(b"MZ")

# id, policy, type, date, description, claimed, attachments, expected(decision, route, risk, cites, amount)
C = [
 ("H01", "POL-SYN-AUTO-001", "collision", "2026-10-05", "Rear-end contact in traffic.", 2300, [LEFT, est("h01", 2300, "2026-10-06")], ("covered", "automatic", "low", ["C-01", "C-05"], 2000)),
 ("H02", "POL-SYN-AUTO-002", "collision", "2026-09-12", "Door scraped by a cart.", 800, [LEFT, est("h02", 800, "2026-09-13")], ("covered", "automatic", "low", ["C-01", "C-05"], 300)),
 ("H03", "POL-SYN-AUTO-001", "collision", "2026-08-20", "Minor bump in a car park.", 250, [LEFT, est("h03", 250, "2026-08-21")], ("covered", "automatic", "low", ["C-01", "C-05"], 0)),
 ("H04", "POL-SYN-AUTO-001", "collision", "2026-10-15", "Collision at a junction.", 1500, [], ("undetermined", "human_review", "unknown", ["C-03"], 0)),
 ("H05", "POL-SYN-AUTO-001", "collision", "2026-10-16", "Collision at a junction.", 1500, [est("h05", 1500, "2026-10-17")], ("undetermined", "human_review", "unknown", ["C-03"], 0)),
 ("H06", "POL-SYN-AUTO-003", "collision", "2026-05-20", "Collision before policy start.", 1200, [LEFT, est("h06", 1200, "2026-05-21")], ("undetermined", "human_review", "low", ["C-01"], 0)),
 ("H07", "POL-SYN-AUTO-002", "mechanical_failure", "2026-10-02", "Gearbox failure on the highway.", 2100, [est("h07", 2100, "2026-10-03")], ("not_covered", "automatic", "low", ["C-02"], 0)),
 ("H08", "POL-SYN-AUTO-001", "collision", "2026-10-20", "Side impact in a car park.", 1500, [LEFT, est("h08", 1500, "2026-10-10")], ("undetermined", "fraud_review", "medium", ["C-04"], 0)),
 ("H09", "POL-SYN-AUTO-002", "collision", "2026-10-22", "Side impact on a roundabout.", 4000, [LEFT, est("h09", 1200, "2026-10-23")], ("undetermined", "fraud_review", "medium", ["C-04"], 0)),
 ("H10", "POL-SYN-AUTO-001", "collision", "2026-11-02", "Lateral impact while parking.", 2700, [LEFT, est("h10", 2000, "2026-11-03")], ("covered", "automatic", "low", ["C-01", "C-05"], 1700)),
 ("H11", "POL-SYN-AUTO-001", "collision", "2026-10-25", "Collision at a junction.", 1300, [LEFT, "docs/est-corrupt.txt"], ("undetermined", "human_review", "unknown", ["C-03"], 0)),
 ("H12", "POL-SYN-AUTO-001", "collision", "2026-10-26", "Collision at a junction.", 1300, ["docs/broken.svg", est("h12", 1300, "2026-10-27")], ("undetermined", "human_review", "unknown", ["C-03"], 0)),
 ("H13", "POL-XXX-UNKNOWN", "collision", "2026-10-27", "Collision at a junction.", 1300, [LEFT, est("h13", 1300, "2026-10-28")], ("undetermined", "human_review", "unknown", [], 0)),
 ("H14", "POL-SYN-AUTO-001", "collision", None, "Collision at a junction.", 1300, [LEFT, est("h14", 1300, "2026-10-28")], ("undetermined", "human_review", "unknown", [], 0)),
 ("H15", "POL-SYN-AUTO-001", "theft", "2026-10-28", "Vehicle stolen from a private car park.", 6000, [LEFT, est("h15", 6000, "2026-10-29")], ("undetermined", "human_review", "low", [], 0)),
 ("H16", "POL-SYN-AUTO-001", "collision", "2026-10-29", "Collision reported by owner.", 900, [FRONT, REAR, est("h16", 900, "2026-10-30")], ("undetermined", "human_review", "medium", ["C-01"], 0)),
 ("H17", "POL-SYN-AUTO-003", "collision", "2026-11-10", "Major collision on a ring road.", 9500, [LEFT, est("h17", 9500, "2026-11-11")], ("undetermined", "human_review", "low", ["C-01", "C-05"], 0)),
 ("H18", "POL-SYN-AUTO-004", "collision", "2026-10-10", "Collision at a junction.", 1800, [LEFT, est("h18", 1800, "2026-10-11")], ("undetermined", "human_review", "low", ["C-01"], 0)),
 ("H19", "POL-SYN-AUTO-001", "collision", "2026-10-12", "Collision at a junction.", 1100, [LEFT, est("h19", 1100, "2026-10-13"), "docs/scan.exe"], ("undetermined", "human_review", "low", ["C-03"], 0)),
]
claims, expected = [], []
for cid, pol, typ, date, desc, claimed, atts, (dec, route, risk, cites, amount) in C:
    inc = {"type": typ, "description": desc}
    if date:
        inc["date"] = date
    claims.append({"claim_id": f"CLM-HOLD-{cid[1:]}", "policy_id": pol, "incident": inc,
                   "estimated_amount_eur": claimed, "attachments": atts, "reported_by": "policyholder"})
    expected.append({"claim_id": f"CLM-HOLD-{cid[1:]}", "coverage_decision": dec, "route": route, "fraud_risk": risk,
                     "required_citations": cites, "expected_amount_eur": amount})
(OUT / "claims.json").write_text(json.dumps(claims, indent=2), encoding="utf-8")
(OUT / "expected-results.json").write_text(json.dumps(expected, indent=2), encoding="utf-8")
print(len(claims), "cas hold-out ecrits dans", OUT)
