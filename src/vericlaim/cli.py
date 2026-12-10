"""CLI de demonstration:  python -m vericlaim demo | run <claims.json> [--id ID] [--out DIR]"""
import argparse
import json
import sys

from .config import ROOT
from .pipeline import DEFAULT_CONTRACT, run_claims_file


def show(res):
    st, d = res["store"], res["decision"]
    print(f"\n{'=' * 78}\nDOSSIER {st['claim_id']}\n{'=' * 78}")
    print("EvidenceStore (preuves):")
    for e in st["evidences"]:
        print(f"  {e['evidence_id']:<34} [{e['source_type']:<8}] conf={e['confidence']:<4} {e['claim'][:70]}")
    print(f"Coherence: {st['consistency']['status']}  {st['consistency']['issues']}")
    print(f"Fraude: score={st['fraud']['score']} risque={st['fraud'].get('risk_level')}")
    for s in st["fraud"]["signals"]:
        print(f"   - {s}")
    print("\nDECISION:")
    print(json.dumps(d, indent=2, ensure_ascii=False))
    print("\nLETTRE (brouillon):\n" + res["letter"])


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="vericlaim")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="dossier de demonstration data/sample-claim")
    r = sub.add_parser("run", help="traiter un fichier de dossiers")
    r.add_argument("claims")
    r.add_argument("--id")
    r.add_argument("--policies")
    r.add_argument("--contract", default=str(ROOT / DEFAULT_CONTRACT))
    r.add_argument("--out", default="outputs/runs")
    a = ap.parse_args(argv)
    if a.cmd == "demo":
        results = run_claims_file(ROOT / "data/sample-claim/claim.json", policies_path=ROOT / "data/synthetic-dataset/policies.json",
                                  contract_path=ROOT / DEFAULT_CONTRACT, out_dir=ROOT / "outputs/runs")
    else:
        results = run_claims_file(a.claims, a.policies, a.contract, a.out, a.id)
    for res in results:
        show(res)


if __name__ == "__main__":
    main()
