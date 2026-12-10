# VeriClaim - équipe NEUVEX (HackShield Graduate Hackathon E2)

Prototype de traitement de sinistres auto : **dossier -> EvidenceStore -> décision traçable + score de fraude expliqué + projet de lettre**.
Solution **100 % locale, sans LLM ni clé API**, déterministe et reproductible (niveau « intermédiaire » de BRIEF.md).
Branche de rendu : `BRANCH_NEUVEX`. Le README du kit organisateur est conservé dans l'historique git.

## Installation (Python >= 3.10)
```bash
pip install -r requirements.txt          # jsonschema, pytest, pypdf (optionnel, lecture de vrais PDF)
export PYTHONPATH=src                     # Windows PowerShell : $env:PYTHONPATH="src"
```

## Lancer
```bash
python -m vericlaim demo                                              # dossier data/sample-claim
python -m vericlaim run data/synthetic-dataset/claims.json            # les 4 cas CLM-SYN-001..004
python -m vericlaim run data/synthetic-dataset/claims.json --id CLM-SYN-003
python -m vericlaim.evaluate                                          # dev (4) + hold-out (19) -> results/
python -m pytest -q                                                   # 31 tests (4 cas, perturbations, arbitre aveugle)
```
Sorties : `results/metrics.json`, `results/example-decision.json`, `results/decisions/<claim>/{evidence_store,decision,trace}.json + letter.txt`,
`outputs/rejections.jsonl` (toute sortie invalide rejetee reste observable).

## Architecture (code = orchestrateur, voir ARCHITECTURE.md)
```
claims.json -> validation (loader) -> classification des pieces
   -> agents: form | image (SVG) | pdf/devis        -> EvidenceStore (contracts/evidence-store.schema.json)
   -> raisonneur contrat (clauses C-xx, applicabilité)
   -> auditeur de cohérence -> agrégateur de fraude -> clause C-04
   -> validation du store -> ARBITRE AVEUGLE (reçoit seulement le store) -> validation des citations
   -> décision (contracts/decision.schema.json) + lettre
```
| Module | Rôle |
|---|---|
| `loader.py` | valide/normalise 2 formats de dossier, erreurs `invalid_input` |
| `extractors/{form,pdf,image}.py` | preuves structurées (regex, XML/SVG) ; échec -> `low_quality` / `extraction_failed` |
| `contract.py` | parse le contrat, récupération lexicale, applicabilité de C-01..C-05 -> preuves `contract` |
| `consistency.py`, `fraud.py` | contradictions + signaux pondérés (poids dans `config.py`) |
| `arbiter.py` | décision en lisant **uniquement** le store (aucun import I/O, testé) |
| `validation.py` | schémas, doublons, citations inexistantes -> rejet + log |
| `pipeline.py` | orchestration, repli explicite vers revue humaine, traces par agent |

Règles de décision (ordre) : exclusion (C-02) -> refus auto ; contradiction matérielle ou score >= 0.5 -> **revue fraude** (C-04, sans accusation) ;
hors période -> revue ; pièce manquante/illisible -> revue (C-03) ; ambiguïté -> revue ; sinon **couvert** = devis - franchise (C-01, C-05)
sauf si > 5000 EUR (plafond configurable, hypothèse d'équipe) ou confiance < 0.6.

## Résultats (voir results/metrics.json)
23 cas (4 dev + 19 hold-out) : exactitude décision/route 100 %, 0 citation invalide, 100 % des cas à risque transmis à un humain, latence ~1 ms, coût 0 EUR.
**Ces 100 % ne prouvent pas la généralisation** : règles et hold-out écrits par la même équipe (limites dans REPORT_MATERIAL.md).

## Données et licences
Données 100 % synthétiques (kit organisateur + `data/holdout/` généré par `tools/make_holdout.py`). VehiDE (Apache 2.0) non utilisé dans cette version.
Aucun secret ni donnée personnelle : `.env` ignoré, `.env.example` vide.
