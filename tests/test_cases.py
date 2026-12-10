"""Les quatre cas officiels + le dossier de demonstration."""
import json
from pathlib import Path

import pytest

from vericlaim.validation import missing_citations

ROOT = Path(__file__).resolve().parents[1]
IDS = ["CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"]


@pytest.mark.parametrize("cid", IDS)
def test_official_case(cid, run, dev_claims, expected):
    r = run(dev_claims[cid])
    d, e = r["decision"], expected[cid]
    assert d["decision"] == e["coverage_decision"]
    assert d["route"] == e["route"]
    assert d["fraud_risk"] == e["fraud_risk"]
    for clause in e["required_citations"]:
        assert clause in d["clause_ids"], f"{clause} non cite"
    assert missing_citations(d, r["store"]) == []


def test_001_deductible_applied(run, dev_claims):
    d = run(dev_claims["CLM-SYN-001"])["decision"]
    assert d["eligible_amount_eur"] == 1550 and d["route"] == "automatic" and d["fraud_score"] < 0.2


def test_002_does_not_invent_a_conclusion(run, dev_claims):
    d = run(dev_claims["CLM-SYN-002"])["decision"]
    assert d["decision"] == "undetermined" and d["eligible_amount_eur"] == 0 and d["needs_human_review"]


def test_003_no_automatic_accusation(run, dev_claims):
    r = run(dev_claims["CLM-SYN-003"])
    text = (r["decision"]["explanation"] + r["letter"]).lower()
    assert r["decision"]["route"] == "fraud_review" and "contradictions" not in r["letter"].lower()
    assert "aucune conclusion de fraude" in text and "frauduleu" not in r["letter"].lower()
    assert r["store"]["consistency"]["status"] == "inconsistent" and len(r["store"]["consistency"]["issues"]) >= 2


def test_004_exclusion_cites_c02(run, dev_claims):
    d = run(dev_claims["CLM-SYN-004"])["decision"]
    assert d["decision"] == "not_covered" and "C-02" in d["clause_ids"] and d["fraud_risk"] == "low"


def test_demo_sample_claim(run):
    root = ROOT / "data/sample-claim"
    raw = json.loads((root / "claim.json").read_text("utf-8"))
    r = run(raw, base=root)
    d = r["decision"]
    assert (d["decision"], d["route"], d["eligible_amount_eur"]) == ("covered", "automatic", 1550)
    golden = {e["evidence_id"] for e in json.loads((root / "expected-evidence-store.json").read_text("utf-8"))["evidences"]}
    assert golden - {"ev-policy-collision-coverage"} <= {e["evidence_id"] for e in r["store"]["evidences"]}
