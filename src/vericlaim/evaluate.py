"""Evaluation: dev (4 cas fournis) + hold-out (19 cas ecrits a part). python -m vericlaim.evaluate"""
import json
import math
import sys
import time
from pathlib import Path

from .config import ROOT
from .loader import load_json
from .pipeline import DEFAULT_CONTRACT, run_claims_file
from .validation import missing_citations

DEV_AMOUNTS = {"CLM-SYN-001": 1550}
SPLITS = {"dev": ROOT / "data/synthetic-dataset", "holdout": ROOT / "data/holdout"}


def p95(xs):
    xs = sorted(xs)
    return xs[max(0, math.ceil(0.95 * len(xs)) - 1)] if xs else 0.0


def evaluate_split(name, directory, out_dir):
    expected = {e["claim_id"]: e for e in load_json(directory / "expected-results.json")}
    results = run_claims_file(directory / "claims.json", directory / "policies.json", ROOT / DEFAULT_CONTRACT, out_dir)
    rows, bad_cites, calls, fails, lat = [], 0, {}, {}, []
    for r in results:
        d, st, t = r["decision"], r["store"], r["trace"]
        e = expected[d["claim_id"]]
        amount = e.get("expected_amount_eur", DEV_AMOUNTS.get(d["claim_id"]))
        missing = missing_citations(d, st)
        bad_cites += bool(missing)
        for a, n in t["calls"].items():
            calls[a] = calls.get(a, 0) + n
        for a, n in t["failures"].items():
            fails[a] = fails.get(a, 0) + n
        lat.append(t["total_ms"])
        rows.append({
            "claim_id": d["claim_id"], "split": name,
            "decision": d["decision"], "expected_decision": e["coverage_decision"],
            "route": d["route"], "expected_route": e["route"],
            "fraud_risk": d["fraud_risk"], "expected_fraud_risk": e["fraud_risk"], "fraud_score": d["fraud_score"],
            "decision_ok": d["decision"] == e["coverage_decision"], "route_ok": d["route"] == e["route"],
            "risk_ok": d["fraud_risk"] == e["fraud_risk"],
            "citations_ok": not missing,
            "required_citations_found": all(c in d["clause_ids"] for c in e["required_citations"]),
            "amount_ok": None if amount is None else d["eligible_amount_eur"] == amount,
            "error_states": d.get("error_states", []), "latency_ms": t["total_ms"]})
    return rows, {"calls": calls, "failures": fails, "bad_cites": bad_cites, "latencies": lat}


def summarize(rows, aux):
    n = len(rows)
    rate = lambda k: round(sum(r[k] for r in rows) / n, 3) if n else None
    amt = [r["amount_ok"] for r in rows if r["amount_ok"] is not None]
    pred_auto = [r for r in rows if r["route"] == "automatic"]
    exp_manual = [r for r in rows if r["expected_route"] != "automatic"]
    tp = sum(r["route"] == "fraud_review" and r["expected_route"] == "fraud_review" for r in rows)
    fp = sum(r["route"] == "fraud_review" and r["expected_route"] != "fraud_review" for r in rows)
    fn = sum(r["route"] != "fraud_review" and r["expected_route"] == "fraud_review" for r in rows)
    tn = n - tp - fp - fn
    prec, rec = (tp / (tp + fp) if tp + fp else None), (tp / (tp + fn) if tp + fn else None)
    f1 = (2 * prec * rec / (prec + rec)) if prec and rec else None
    lat = aux["latencies"]
    return {
        "n_cases": n,
        "decision_accuracy": rate("decision_ok"), "route_accuracy": rate("route_ok"),
        "fraud_risk_label_accuracy": rate("risk_ok"),
        "human_review_rate": round(sum(r["route"] != "automatic" for r in rows) / n, 3),
        "auto_route_precision": round(sum(r["expected_route"] == "automatic" for r in pred_auto) / len(pred_auto), 3) if pred_auto else None,
        "human_review_recall (cas a risque transmis a un humain)": round(sum(r["route"] != "automatic" for r in exp_manual) / len(exp_manual), 3) if exp_manual else None,
        "invalid_citation_rate": round(aux["bad_cites"] / n, 3),
        "required_clause_citation_rate": rate("required_citations_found"),
        "eligible_amount_exact_match": round(sum(amt) / len(amt), 3) if amt else None,
        "fraud_review": {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                         "precision": None if prec is None else round(prec, 3), "recall": None if rec is None else round(rec, 3),
                         "f1": None if f1 is None else round(f1, 3)},
        "latency_ms": {"mean": round(sum(lat) / n, 2), "p95": round(p95(lat), 2)},
        "agent_failure_rate": {a: round(aux["failures"].get(a, 0) / c, 3) for a, c in aux["calls"].items()},
        "estimated_cost_eur_per_claim": 0.0,
    }


def main():
    for s in (sys.stdout,):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    out = ROOT / "results"
    (out / "decisions").mkdir(parents=True, exist_ok=True)
    all_rows, report = [], {}
    agg = {"calls": {}, "failures": {}, "bad_cites": 0, "latencies": []}
    for name, d in SPLITS.items():
        rows, aux = evaluate_split(name, d, out / "decisions")
        report[name] = summarize(rows, aux)
        all_rows += rows
        for k in ("calls", "failures"):
            for a, v in aux[k].items():
                agg[k][a] = agg[k].get(a, 0) + v
        agg["bad_cites"] += aux["bad_cites"]
        agg["latencies"] += aux["latencies"]
    report["all"] = summarize(all_rows, agg)
    report["score_distribution"] = {r["claim_id"]: r["fraud_score"] for r in all_rows}
    report["mismatches"] = [r for r in all_rows if not (r["decision_ok"] and r["route_ok"] and r["risk_ok"] and r["citations_ok"]
                                                         and r["required_citations_found"] and r["amount_ok"] is not False)]
    (out / "metrics.json").write_text(json.dumps({"report": report, "cases": all_rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    dev1 = next(Path(out / "decisions").glob("CLM-SYN-001/decision.json"))
    (out / "example-decision.json").write_text(dev1.read_text(encoding="utf-8"), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("score_distribution",)}, indent=2, ensure_ascii=False))
    print("\nCas | decision | route | risque | citations | montant")
    for r in all_rows:
        flag = lambda v: "OK" if v else ("--" if v is None else "KO")
        print(f"{r['claim_id']:<13} {r['decision']:<12} {r['route']:<13} {r['fraud_risk']:<8} "
              f"dec={flag(r['decision_ok'])} route={flag(r['route_ok'])} risk={flag(r['risk_ok'])} cit={flag(r['citations_ok'])} "
              f"amt={flag(r['amount_ok'])} {r['error_states']}")


if __name__ == "__main__":
    main()
