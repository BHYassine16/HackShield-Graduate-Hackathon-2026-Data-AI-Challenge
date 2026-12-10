# VeriClaim draft audit (Phase 1)

Audit date: 2026-12-10  
Scope: supplied unzipped checkout only. The referenced `CHALLENGE_UNDERSTANDING.md`, rubric, and `EVALUATOR_GUIDE.md` were not present in the checkout or its parent directory, so rubric point values cannot be verified. Findings below map to the requirements in the task brief and use estimated point exposure (not official rubric scores).

## Baseline commands and results

| Command | Result |
|---|---|
| `pip install -r requirements.txt` | First attempt failed because the sandbox could not resolve PyPI. After approved network escalation it succeeded: `pytest 9.2.0`, `pypdf 7.3.1`; `jsonschema 4.23.0` was already installed. |
| `PYTHONPATH=src python -m pytest -q` | Could not create pytest's default temp directory in the sandbox. Retried as `PYTHONPATH=src python -m pytest -q --basetemp=.pytest-tmp`: **31 passed, 4 warnings in 1.93s**. |
| `PYTHONPATH=src python -m vericlaim.evaluate` | Exit 0; **23 cases**, no mismatches. Dev: 4/4 decision and route matches; hold-out: 19/19. Fraud-review counts: dev TP=1/FP=0/FN=0/TN=3; hold-out TP=2/FP=0/FN=0/TN=17. These are not generalization evidence: the hold-out generator, rules, and labels are from the same team, with only two hold-out fraud-review positives. |

Actual evaluation latency was dev mean 6.85 ms/p95 8.62 ms and hold-out mean 5.22 ms/p95 7.59 ms. This disagrees with the stale `REPORT_MATERIAL.md` claim of about 1 ms/p95 1.2 ms. The evaluator also reports classifier failure rate 100% on hold-out because unsupported attachments are intentionally rejected; describe this as expected rejection behavior, not an agent outage.

The supplied directory is not a Git repository (`git rev-parse` fails), so there is no current branch and no commit history to inspect. The requested `BRANCH_NEUVEX` cannot be confirmed from this artifact.

## Requirement and rubric-risk review

Point exposures are rough planning estimates because the actual rubric was unavailable; categories may overlap.

| Criterion / requirement | Finding | Estimated points at risk |
|---|---|---:|
| Deterministic orchestration | `pipeline.py` explicitly calls validation, extraction, contract, consistency, fraud and arbitration in code. No LLM or dynamic step selection is present. | 0–2 |
| Blind arbiter | `arbiter_decide` receives the store only; current code uses store helpers/config and no filesystem/network API. Runtime monkeypatch and raw-file-absent tests support this. Static import test is only a substring check and the tests do not establish isolation against every indirect capability. | 0–2 |
| Evidence citations and invalid citation rejection | Schema and validation check evidence IDs/clause IDs exist; rejection logs are tested. They do not establish that a cited item semantically supports the conclusion. `citations` can also contain arbitrary extras because validation checks `evidence_citations` and `clause_ids`, not exact consistency of the combined list. | 1–4 |
| Four required case outcomes | The supplied dataset uses `CLM-SYN-001..004`, not the task’s `001..004` identifiers, but scenarios and current routes match: 001 covered/automatic/1550; 002 human review/C-03; 003 fraud review/C-01+C-04 with no automatic accusation; 004 not covered/C-02/low risk. Existing tests assert these outcomes and amount for 001. | 0–2 |
| Contract retrieval and applicability | Clause parsing/applicability are hand-coded by title/text keywords and one collision coverage rule. Retrieval score is calculated but does not affect selection or applicability; every parsed clause is appended. This is explainable for this synthetic contract, but not general contract RAG. | 2–5 |
| Extraction and robustness | Text/PDF estimates are regex-based, and image analysis only interprets synthetic SVG color/labels; raster inputs fail to review. Several malformed/missing-input paths are tested. Path containment is not enforced for attachment references (see bug below). | 2–5 |
| Fraud risk handling | Score is a configured weighted heuristic, not calibrated. Dataset tests cannot validate real fraud performance. The 004 exclusion short-circuits fraud scoring to low even where documentary discrepancies are warned; defensible only as a payment-risk convention, not a general fraud-risk conclusion. | 2–5 |
| Metrics and evaluation integrity | Evaluator produces confusion counts and latency, but there are too few positives, no confidence intervals or threshold sweep, and labels were authored by the same team as rules. The test only checks hold-out size, citation rate, review recall, and decision accuracy. | 2–5 |
| Report and demo readiness | `REPORT_MATERIAL.md` is a short results note, not a complete PDF report outline; latency is stale, some split figures are rounded/reported incorrectly, and methodology/architecture/limitations/risks/illustrative case discussion need a structured report. Referenced `ARCHITECTURE.md` and challenge guide are also absent. | 2–5 |
| Reproducibility and delivery | Dependencies are small and execution is offline once installed. No Git metadata exists in the provided checkout, preventing branch/commit verification and the requested commit discipline. | 1–4 |
| Privacy and data licensing | `.gitignore` excludes raw data and local env files; no secrets were found in the reviewed tracked candidate files. Since there is no Git history and the rubric/brief are absent, prior commits and the authorization/provenance of the included files cannot be verified. | 0–4 |

## Bugs and material risks

### Clear security bug: attachment paths can escape the claim directory

`loader.normalize_claim` joins `base_dir` with an attachment path but never resolves and constrains the result to `base_dir`. A claim can point to `../../...` or an absolute path; PDF/text and SVG extractors then read it. This violates the no-unauthorized-data rule and should be fixed before using untrusted claims. Add a regression test proving traversal and absolute paths are rejected into an explicit review/error state without opening the target.

### Evaluation metric edge case

`evaluate.summarize` computes F1 with `if prec and rec`; when either is exactly zero, it reports `None` instead of numeric zero. Current counts hide this defect. Change to explicit `is not None` checks and test zero-precision/zero-recall cases.

### Stale report numbers and claims

`REPORT_MATERIAL.md` says mean latency ~1 ms/p95 ~1.2 ms, unlike current run; it does not include exact reproducibility metadata or all rubric report sections. The current evaluate run is only about 5–9 ms. Update only after agreeing on improvements/report scope.

### Test coverage quality

The 31 tests are not all trivial: they exercise four expected scenarios, missing/unreadable/malformed/unsupported attachments, schema rejection, citation rejection/logging, low confidence, and an arbiter crash. Limits: hold-out assertions accept a broad aggregate threshold and are derived from co-authored labels; no mutation/property testing exists; arbitrary file-path escape is untested; semantic support for citations is not tested; static arbiter import inspection can be bypassed; the blind arbiter receives a mutable ordinary dict.

## Claim behavior assessment

- **001**: covered/automatic with C-01 and C-05; eligible amount 1550 EUR and confidence/evidence are aligned for the synthetic fixture.
- **002**: undetermined/human review with C-03 is conservative for missing estimate evidence. The specific task requires C-03; supplied test verifies this.
- **003**: fraud review with C-01 and C-04; explanation explicitly says no automated fraud conclusion and letter does not accuse. This is defensible as a review route, while score magnitude remains heuristic.
- **004**: not covered/automatic with C-02 and low displayed risk. Suppressing fraud scoring because the event is excluded avoids treating an unpaid claim discrepancy as a fraud finding, but a blanket suppression can hide independently relevant risk signals. Keep low risk only if documented as a deliberate “payment fraud triage” policy; otherwise separate coverage outcome from risk scoring.

## Prioritized improvement list (estimated effort)

Effort estimates are engineering hours, excluding review/approval and report writing with a supplied rubric.

| Priority | Improvement | Why | Effort |
|---:|---|---|---:|
| P0 | Enforce resolved attachment-path containment; add traversal/absolute-path tests | Prevent unauthorized local file reads | 1–2 h |
| P0 | Correct F1 zero edge case; add metric unit tests | Ensure honest metrics for adverse classifier outcomes | 0.5–1 h |
| P0 | Obtain missing challenge understanding, rubric, evaluator guide; verify required deliverables and actual points | Essential to accurately audit and prioritize rubric coverage | 1–2 h after files supplied |
| P1 | Seeded synthetic claim generator with independent contract-rule oracle and frozen dev/test split | Better controlled, broader evidence than 19 hand-authored hold-out cases | 8–16 h |
| P1 | Mutation suite and safe-behavior rate with per-stage failure attribution | Tests safety behavior under systematic corruptions | 4–8 h |
| P1 | Evidence-support checks and counterfactual explanations | Improve decision traceability beyond ID existence | 4–8 h |
| P1 | Rewrite `REPORT_MATERIAL.md` against the official report outline with measured metrics and explicit limitations | Improve report completeness and correct stale figures | 3–5 h after rubric supplied |
| P2 | Optional raster image model path, local or API with deterministic fallback | Adds image coverage but adds dependencies/operational risk | 8–20 h |
| P2 | Optional schema-constrained LLM extraction and measurement of cost/latency/accuracy | Not needed for current deterministic baseline; only pursue if rubric rewards it | 6–12 h |
| P3 | Minimal review dashboard | Lowest rubric value per stated priority; demo convenience | 5–10 h |

## Phase 1 boundary

No implementation or report-material edits have been made. This file is the requested audit artifact. The immediate implementation fixes are clear, but I am stopping here for review as requested before editing code or other deliverables.
