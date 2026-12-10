"""Orchestrateur DETERMINISTE: le code decide des etapes, des erreurs et du routage (aucun LLM)."""
import json
import time
from pathlib import Path

from .arbiter import arbiter_decide, build_decision
from .consistency import audit
from .contract import parse_clauses, refresh_fraud_clause, retrieve_clauses
from .errors import InvalidInputError, PipelineError
from .extractors.form import extract_form
from .extractors.image import extract_image
from .extractors.pdf import extract_estimate
from .fraud import score_fraud
from .letter import draft_letter
from .loader import load_json, normalize_claim
from .states import ClaimState
from .store_utils import make_ev
from .validation import InvalidOutputError, validate_decision, validate_evidence_store

DEFAULT_CONTRACT = "data/synthetic-dataset/contracts/auto-policy-synthetic.md"


class _Trace(dict):
    def __init__(self):
        super().__init__(timings_ms={}, calls={}, failures={}, errors=[])

    def run(self, agent, fn, *args):
        t = time.perf_counter()
        self["calls"][agent] = self["calls"].get(agent, 0) + 1
        try:
            return fn(*args)
        except Exception:
            self["failures"][agent] = self["failures"].get(agent, 0) + 1
            raise
        finally:
            self["timings_ms"][agent] = round(self["timings_ms"].get(agent, 0) + (time.perf_counter() - t) * 1000, 3)


def _empty_store(claim_id="unknown"):
    return {"claim_id": claim_id, "domain": "auto", "evidences": [],
            "fraud": {"score": 0.0, "signals": ["Analyse de fraude non effectuee."], "risk_level": "unknown"},
            "consistency": {"status": "ambiguous", "issues": [], "issue_codes": [], "issue_refs": {}}}


def _finish(store, decision, states, trace, started, out_dir):
    if decision["route"] != "automatic":
        states.append(ClaimState.NEEDS_HUMAN_REVIEW.value)
    decision["error_states"] = list(dict.fromkeys(states))
    trace["total_ms"] = round((time.perf_counter() - started) * 1000, 3)
    result = {"store": store, "decision": decision, "letter": draft_letter(decision), "trace": trace}
    if out_dir:
        d = Path(out_dir) / store["claim_id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "evidence_store.json").write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
        (d / "decision.json").write_text(json.dumps(decision, indent=2, ensure_ascii=False), encoding="utf-8")
        (d / "letter.txt").write_text(result["letter"], encoding="utf-8")
        (d / "trace.json").write_text(json.dumps(trace, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def _fallback(store, state, reason, states, trace, started, out_dir, reset_analysis=True):
    """Etat d'erreur explicite: preuve d'erreur + revue humaine. Jamais de decision automatique."""
    if reset_analysis:
        fresh = _empty_store(store["claim_id"])
        store["fraud"], store["consistency"] = fresh["fraud"], fresh["consistency"]
    store["evidences"] = [e for e in store["evidences"] if e["evidence_id"] != "ev-form-pipeline-error"]
    store["evidences"].append(make_ev("ev-form-pipeline-error", "form", "pipeline", reason, 1.0, pipeline_state=state.value))
    decision = build_decision(store, "undetermined", "human_review",
                              f"Traitement interrompu ({state.value}): {reason}. Dossier transmis a un gestionnaire.",
                              ["ev-form-pipeline-error"], [], 0.3)
    return _finish(store, decision, states + [state.value], trace, started, out_dir)


def process_claim(raw, base_dir, policies, clauses, arbiter=arbiter_decide, out_dir=None):
    started, trace, states = time.perf_counter(), _Trace(), []
    cid = raw.get("claim_id") if isinstance(raw, dict) and isinstance(raw.get("claim_id"), str) else "unknown"
    store = _empty_store(cid)

    # 1) Validation d'entree
    try:
        claim = trace.run("validation", normalize_claim, raw, base_dir, policies)
    except InvalidInputError as e:
        trace["errors"].append({"agent": "validation", "state": e.state.value, "message": str(e)})
        return _fallback(store, e.state, str(e), states, trace, started, out_dir)
    store["claim_id"] = claim["claim_id"]

    # 2) Extraction (agents specialistes) -> EvidenceStore
    store["evidences"] += trace.run("form_agent", extract_form, claim)
    got = {"pdf": False, "image": False}
    failed = {"pdf": False, "image": False}
    issues = []
    for att in claim["attachments"]:
        kind = att["type"]
        agent = {"image": "image_agent", "pdf": "pdf_agent"}.get(kind, "classifier")
        try:
            if kind == "image":
                store["evidences"] += trace.run(agent, extract_image, att)
            elif kind == "pdf":
                store["evidences"] += trace.run(agent, extract_estimate, att)
            else:
                trace.run(agent, _reject_unsupported, att)
            if kind in got:
                got[kind] = True
        except Exception as e:
            state = e.state if isinstance(e, PipelineError) else ClaimState.EXTRACTION_FAILED
            states.append(state.value)
            issues.append(f"{att['name']}: {e}")
            if kind in failed:
                failed[kind] = True
            trace["errors"].append({"agent": agent, "file": att["name"], "state": state.value, "message": str(e)})

    for kind, key, label in (("pdf", "repair_estimate", "devis de reparation"), ("image", "damage_photo", "photo de dommage")):
        if not got[kind]:
            reason = "extraction_failed" if failed[kind] else "not_provided"
            slug = "repair-estimate" if kind == "pdf" else "damage-photo"
            store["evidences"].append(make_ev(f"ev-form-missing-{slug}", "form", "claim#attachments",
                                              f"Aucun {label} exploitable n'est disponible ({reason}).", 0.95,
                                              missing=key, reason=reason))
    if issues:
        store["evidences"].append(make_ev("ev-form-attachment-issue", "form", "claim#attachments",
                                          "Pieces jointes non traitees: " + " | ".join(issues), 0.95,
                                          pipeline_issues=issues))

    # 3) Raisonneur contrat, auditeur de coherence, agregateur de fraude (lisent uniquement l'EvidenceStore)
    trace.run("contract_agent", retrieve_clauses, store, clauses)
    store["consistency"] = trace.run("consistency_auditor", audit, store)
    store["fraud"] = trace.run("fraud_aggregator", score_fraud, store)
    refresh_fraud_clause(store)

    # 4) Validation de l'EvidenceStore puis arbitre aveugle, puis validation des citations
    try:
        validate_evidence_store(store)
    except InvalidOutputError as e:
        trace["errors"].append({"agent": "store_validation", "state": "extraction_failed", "message": str(e)})
        return _fallback(store, ClaimState.EXTRACTION_FAILED, "EvidenceStore invalide: " + "; ".join(e.errors[:3]),
                         states, trace, started, out_dir)
    try:
        decision = trace.run("arbiter", arbiter, json.loads(json.dumps(store)))   # copie: l'arbitre ne voit que le contenu du store
        validate_decision(decision, store)
    except InvalidOutputError as e:
        trace["errors"].append({"agent": "arbiter", "state": "citation_invalid", "message": str(e)})
        return _fallback(store, ClaimState.CITATION_INVALID, "decision rejetee: " + "; ".join(e.errors[:3]),
                         states, trace, started, out_dir, reset_analysis=False)
    except Exception as e:
        trace["errors"].append({"agent": "arbiter", "state": "needs_human_review", "message": repr(e)})
        return _fallback(store, ClaimState.NEEDS_HUMAN_REVIEW, f"arbitre en echec ({e!r})", states, trace, started,
                         out_dir, reset_analysis=False)
    return _finish(store, decision, states, trace, started, out_dir)


def _reject_unsupported(att):
    raise InvalidInputError(f"type de fichier non supporte: {att['name']}")


def load_context(policies_path, contract_path=DEFAULT_CONTRACT):
    return load_json(policies_path), parse_clauses(Path(contract_path).read_text(encoding="utf-8"))


def run_claims_file(claims_path, policies_path=None, contract_path=DEFAULT_CONTRACT, out_dir=None, only=None):
    claims_path = Path(claims_path)
    raw = load_json(claims_path)
    raws = raw if isinstance(raw, list) else [raw]
    policies, clauses = load_context(policies_path or claims_path.parent / "policies.json", contract_path) \
        if (policies_path or (claims_path.parent / "policies.json").exists()) else ([], parse_clauses(Path(contract_path).read_text(encoding="utf-8")))
    return [process_claim(r, claims_path.parent, policies, clauses, out_dir=out_dir)
            for r in raws if only is None or r.get("claim_id") == only]
