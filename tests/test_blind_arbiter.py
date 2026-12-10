import builtins
import json
import subprocess
import sys
from pathlib import Path

import pytest

from vericlaim.arbiter import arbiter_decide


def test_arbiter_never_touches_files_or_network(run, dev_claims, monkeypatch):
    store = run(dev_claims["CLM-SYN-001"])["store"]

    def forbidden(*a, **k):
        raise AssertionError("l'arbitre a tente d'acceder a une piece brute")
    monkeypatch.setattr(builtins, "open", forbidden)
    for target in ("pathlib.Path.read_bytes", "pathlib.Path.read_text", "pathlib.Path.open", "socket.socket"):
        monkeypatch.setattr(target, forbidden)
    assert arbiter_decide(json.loads(json.dumps(store)))["decision"] == "covered"


def test_arbiter_runs_with_raw_files_absent(run, dev_claims, tmp_path):
    """Test minimal d'ARCHITECTURE.md: l'arbitre s'execute sans les pieces brutes, depuis un store serialise seul."""
    store = run(dev_claims["CLM-SYN-004"])["store"]
    p = tmp_path / "store.json"
    p.write_text(json.dumps(store), encoding="utf-8")
    code = ("import json,sys; sys.path.insert(0,'src'); from vericlaim.arbiter import arbiter_decide;"
            f"print(arbiter_decide(json.load(open(r'{p}')))['decision'])")
    root = Path(__file__).resolve().parents[1]
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(root))
    assert out.stdout.strip() == "not_covered", out.stderr


def test_arbiter_module_has_no_io_imports():
    import vericlaim.arbiter as a
    src = open(a.__file__, encoding="utf-8").read()
    for forbidden in ("import os", "import pathlib", "from pathlib", "import requests", "import socket", "open("):
        assert forbidden not in src
