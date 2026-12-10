"""Validation des sorties : schema, citations, rejet explicite et observable (outputs/rejections.jsonl)."""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

from . import config

SCHEMA_DIR = config.ROOT / "contracts"
_store_validator = Draft202012Validator(json.loads((SCHEMA_DIR / "evidence-store.schema.json").read_text("utf-8")))
_decision_validator = Draft202012Validator(json.loads((SCHEMA_DIR / "decision.schema.json").read_text("utf-8")))
REJECTION_LOG = config.OUTPUT_DIR / "rejections.jsonl"
log = logging.getLogger("vericlaim")


class InvalidOutputError(Exception):
    def __init__(self, stage, errors):
        self.stage, self.errors = stage, errors
        super().__init__(f"[{stage}] sortie invalide: {errors}")


def record_rejection(stage, payload, errors):
    REJECTION_LOG.parent.mkdir(parents=True, exist_ok=True)
    entry = {"ts": datetime.now(timezone.utc).isoformat(), "stage": stage, "errors": errors, "payload": payload}
    with REJECTION_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    log.warning("Sortie rejetee a l'etape %s: %s", stage, errors)


def _schema_errors(validator, obj):
    return [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in validator.iter_errors(obj)]


def validate_evidence_store(store, stage="evidence_store"):
    errors = _schema_errors(_store_validator, store)
    ids = [e.get("evidence_id") for e in store.get("evidences", []) if isinstance(e, dict)]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        errors.append(f"evidence_id en double: {dup}")
    if errors:
        record_rejection(stage, store, errors)
        raise InvalidOutputError(stage, errors)
    return store


def missing_citations(decision, store):
    """Liste les citations qui ne pointent vers rien dans l'EvidenceStore (vide = tout est valide)."""
    known = {e["evidence_id"] for e in store["evidences"]}
    clauses = {e.get("attributes", {}).get("clause_id") for e in store["evidences"] if e["source_type"] == "contract"}
    ev_cites = decision.get("evidence_citations") or []
    missing = [c for c in ev_cites if c not in known]
    missing += [c for c in decision.get("clause_ids") or [] if c not in clauses]
    if not ev_cites:
        missing.append("<aucune citation>")
    return missing


def validate_decision(decision, store, stage="decision"):
    errors = _schema_errors(_decision_validator, decision)
    errors += [f"citation inconnue: {c}" for c in missing_citations(decision, store)]
    if errors:
        record_rejection(stage, decision, errors)
        raise InvalidOutputError(stage, errors)
    return decision
