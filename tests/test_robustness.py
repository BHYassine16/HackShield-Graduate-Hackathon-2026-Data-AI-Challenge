"""Perturbations (piece supprimee, date modifiee, fichier illisible...), citation invalide, sortie invalide."""
import copy
import json

import pytest

from vericlaim import validation
from vericlaim.arbiter import arbiter_decide, build_decision
from vericlaim.validation import InvalidOutputError, validate_evidence_store


def test_deleted_attachment_goes_to_human_review(run, dev_claims, workdir):
    (workdir.parent / "sample-claim/repair-estimate.txt").unlink()          # fichier reference mais supprime
    r = run(dev_claims["CLM-SYN-001"], base=workdir)
    d = r["decision"]
    assert d["route"] == "human_review" and d["decision"] == "undetermined" and "C-03" in d["clause_ids"]
    assert "invalid_input" in d["error_states"] and d["eligible_amount_eur"] == 0


def test_modified_date_outside_policy_period(run, dev_claims):
    raw = copy.deepcopy(dev_claims["CLM-SYN-003"])
    raw["incident"]["date"] = "2026-03-01"          # avant le debut de la police (2026-06-01)
    d = run(raw)["decision"]
    assert d["needs_human_review"] and d["decision"] != "covered"


def test_unreadable_file(run, dev_claims, workdir):
    (workdir.parent / "sample-claim/repair-estimate.txt").write_bytes(b"\xff\xfe\x00\x9a garbage")
    d = run(dev_claims["CLM-SYN-001"], base=workdir)["decision"]
    assert d["route"] == "human_review" and "low_quality" in d["error_states"]


def test_malformed_svg(run, dev_claims, workdir):
    (workdir.parent / "sample-claim/damage-left-side.svg").write_text("<svg><oops", encoding="utf-8")
    d = run(dev_claims["CLM-SYN-001"], base=workdir)["decision"]
    assert d["route"] == "human_review" and "low_quality" in d["error_states"]


def test_unsupported_file_type(run, dev_claims, workdir):
    raw = copy.deepcopy(dev_claims["CLM-SYN-001"])
    raw["attachments"].append("../sample-claim/payload.exe")
    (workdir.parent / "sample-claim/payload.exe").write_bytes(b"MZ")
    d = run(raw, base=workdir)["decision"]
    assert d["route"] == "human_review" and "invalid_input" in d["error_states"]


@pytest.mark.parametrize("mutation", [
    lambda c: c.pop("claim_id"), lambda c: c["incident"].pop("date"),
    lambda c: c.update(policy_id="POL-NOPE"), lambda c: c.update(estimated_amount_eur=-5),
    lambda c: c["incident"].update(date="17/11/2026"),
])
def test_invalid_input_is_explicit(run, dev_claims, mutation):
    raw = copy.deepcopy(dev_claims["CLM-SYN-001"])
    mutation(raw)
    r = run(raw)
    assert r["decision"]["route"] == "human_review" and "invalid_input" in r["decision"]["error_states"]
    assert r["decision"]["citations"], "meme un echec doit rester tracable"


def test_invented_citation_is_rejected_and_logged(run, dev_claims, tmp_path):
    def liar(store):
        d = arbiter_decide(store)
        d["evidence_citations"].append("ev-invented-proof")
        d["citations"].append("ev-invented-proof")
        return d
    r = run(dev_claims["CLM-SYN-001"], arbiter=liar)
    assert r["decision"]["route"] == "human_review" and "citation_invalid" in r["decision"]["error_states"]
    log = validation.REJECTION_LOG.read_text("utf-8")
    assert "ev-invented-proof" in log and '"stage": "decision"' in log


def test_decision_without_citation_is_rejected(run, dev_claims):
    def silent(store):
        d = arbiter_decide(store)
        d["evidence_citations"], d["citations"] = [], []
        return d
    r = run(dev_claims["CLM-SYN-001"], arbiter=silent)
    assert "citation_invalid" in r["decision"]["error_states"]


def test_unknown_clause_id_is_rejected(run, dev_claims):
    def bad(store):
        d = arbiter_decide(store)
        d["clause_ids"].append("C-99")
        return d
    assert "citation_invalid" in run(dev_claims["CLM-SYN-001"], arbiter=bad)["decision"]["error_states"]


def test_arbiter_crash_is_contained(run, dev_claims):
    def boom(store):
        raise RuntimeError("modele indisponible")
    r = run(dev_claims["CLM-SYN-001"], arbiter=boom)
    assert r["decision"]["route"] == "human_review" and "needs_human_review" in r["decision"]["error_states"]


def test_invalid_store_is_rejected(run, dev_claims):
    store = run(dev_claims["CLM-SYN-001"])["store"]
    bad = copy.deepcopy(store)
    bad["fraud"]["score"] = 1.7
    bad["evidences"][0]["evidence_id"] = "EV_Bad Id"
    with pytest.raises(InvalidOutputError):
        validate_evidence_store(bad)
    assert "EV_Bad Id" in validation.REJECTION_LOG.read_text("utf-8")


def test_duplicate_evidence_id_rejected(run, dev_claims):
    store = run(dev_claims["CLM-SYN-001"])["store"]
    store["evidences"].append(copy.deepcopy(store["evidences"][0]))
    with pytest.raises(InvalidOutputError):
        validate_evidence_store(store)


def test_low_confidence_forces_review(run, dev_claims):
    store = run(dev_claims["CLM-SYN-001"])["store"]
    for e in store["evidences"]:
        if e["evidence_id"] == "ev-pdf-estimate-amount":
            e["confidence"] = 0.3
    d = arbiter_decide(store)
    assert d["route"] == "human_review" and d["decision"] == "undetermined"


def test_fraud_score_never_stated_as_proof(run, dev_claims):
    d = run(dev_claims["CLM-SYN-003"])["decision"]
    assert "fraude" in d["explanation"].lower() and "frauduleux" not in d["explanation"].lower()
    assert d["route"] == "fraud_review" and d["decision"] == "undetermined"
