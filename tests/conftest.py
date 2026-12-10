import json
import shutil
from pathlib import Path

import pytest

from vericlaim import validation
from vericlaim.contract import parse_clauses
from vericlaim.loader import load_json

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "data/synthetic-dataset"


@pytest.fixture(autouse=True)
def _rejection_log(tmp_path, monkeypatch):
    monkeypatch.setattr(validation, "REJECTION_LOG", tmp_path / "rejections.jsonl")


@pytest.fixture
def policies():
    return load_json(SYN / "policies.json")


@pytest.fixture
def clauses():
    return parse_clauses((SYN / "contracts/auto-policy-synthetic.md").read_text("utf-8"))


@pytest.fixture
def dev_claims():
    return {c["claim_id"]: c for c in load_json(SYN / "claims.json")}


@pytest.fixture
def expected():
    return {e["claim_id"]: e for e in load_json(SYN / "expected-results.json")}


@pytest.fixture
def run(policies, clauses):
    from vericlaim.pipeline import process_claim

    def _run(raw, base=SYN, **kw):
        return process_claim(raw, base, policies, clauses, **kw)
    return _run


@pytest.fixture
def workdir(tmp_path):
    """Copie du pack synthetique + sample-claim pour pouvoir le perturber (supprimer/modifier des pieces)."""
    d = tmp_path / "data"
    shutil.copytree(ROOT / "data/sample-claim", d / "sample-claim")
    shutil.copytree(SYN, d / "synthetic-dataset")
    return d / "synthetic-dataset"
