from pathlib import Path

from vericlaim.evaluate import evaluate_split, summarize

ROOT = Path(__file__).resolve().parents[1]


def test_holdout_safety_invariants(tmp_path):
    rows, aux = evaluate_split("holdout", ROOT / "data/holdout", tmp_path)
    s = summarize(rows, aux)
    assert s["n_cases"] >= 19
    assert s["invalid_citation_rate"] == 0.0                      # 100 % des citations existent
    assert s["human_review_recall (cas a risque transmis a un humain)"] == 1.0   # aucun cas a risque automatise
    assert s["decision_accuracy"] >= 0.9
