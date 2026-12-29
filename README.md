# SAS — Symbiotic Autoprotection System

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23917127.svg)](https://doi.org/10.5281/zenodo.23917127)
[![Tribunal v1.4.2](https://img.shields.io/badge/Tribunal-v1.4.2-purple)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![16 modules](https://img.shields.io/badge/Modules-16-blue)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![22/22 limitations closed](https://img.shields.io/badge/Limitations-22/22-brightgreen)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![R3.1 Guard](https://img.shields.io/badge/R3.1_Guard-F1_0.833-orange)](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)
[![R3.2 Topological](https://img.shields.io/badge/R3.2_Topological-7%2F7_tests-brightgreen)](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)
[![R3.3 Drift](https://img.shields.io/badge/R3.3_Drift-Break_point-yellow)](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)
[![R3.4 Entropy](https://img.shields.io/badge/R3.4_Entropy-%CE%94H-yellow)](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)
[![R3.5 Kolmogorov](https://img.shields.io/badge/R3.5_Kolmogorov-zlib-yellow)](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)
[![R3.6 Surprisal](https://img.shields.io/badge/R3.6_Surprisal-Token--level-yellow)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![R3.7 Numeric](https://img.shields.io/badge/R3.7_Numeric-Consistency-brightgreen)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![R3.8 Logical](https://img.shields.io/badge/R3.8_Logical-Reasoning-brightgreen)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![R3.9 Synonym](https://img.shields.io/badge/R3.9_Synonym-Rescue-brightgreen)](https://github.com/Leesintheblindmonk1999/SAS-API)
[![kC Threshold](https://img.shields.io/badge/kC_Threshold-abstentions_58%E2%86%921-blue)](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)
[![Hash Chain](https://img.shields.io/badge/Hash_Chain-Bitcoin_anchored-blueviolet)](hash_chain/README.md)
[![R0 Audit](https://img.shields.io/badge/R0%20Audit-Zenodo%2020647532-blueviolet)](https://zenodo.org/records/20647532)
[![R1-D](https://img.shields.io/badge/R1--D-Zenodo%2021282332-blueviolet)](https://zenodo.org/records/21282332)
[![R2.1](https://img.shields.io/badge/R2.1-Zenodo%2021365707-blueviolet)](https://doi.org/10.5281/zenodo.21365707)
[![Landing Page](https://img.shields.io/badge/%F0%9F%8C%90-Landing_Page-0a0e17?style=flat&logo=github)](https://leesintheblindmonk1999.github.io/sas-landing/)
[![API Online](https://img.shields.io/badge/API-online-brightgreen)](https://sas-api.onrender.com)
[![PyPI](https://img.shields.io/pypi/v/sas-client?label=sas-client&color=blue)](https://pypi.org/project/sas-client/)
[![npm](https://img.shields.io/npm/v/sas-audit-client?label=sas-audit-client&color=red)](https://www.npmjs.com/package/sas-audit-client)
[![API Docs](https://img.shields.io/badge/API-FastAPI-009688)](https://sas-api.onrender.com/docs)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](requirements.txt)
[![License](https://img.shields.io/badge/license-GPL--3.0%20%2B%20Durante%20Invariance-blue)](LICENSE.md)
[![Status](https://img.shields.io/badge/status-production%20v1.4.2-brightgreen)](#scope-and-limitations)
[![Benchmark](https://img.shields.io/badge/35%2C613%2B_pairs-11_domains-brightgreen)](https://doi.org/10.5281/zenodo.23917127)
[![F1](https://img.shields.io/badge/F1-0.9933-success)](https://doi.org/10.5281/zenodo.23917127)
[![Precision](https://img.shields.io/badge/Precision-0.9989-success)](https://doi.org/10.5281/zenodo.23917127)
[![Recall](https://img.shields.io/badge/Recall-0.9877-success)](https://doi.org/10.5281/zenodo.23917127)
[![False Positives](https://img.shields.io/badge/FP-22_of_20%2C768_controls-informational)](https://doi.org/10.5281/zenodo.23917127)
[![OTS Proof](https://img.shields.io/badge/OpenTimestamps-proof-blueviolet)](docs/benchmark_complete_20260429_172647.json.ots)

**SAS — Symbiotic Autoprotection System** is an open-source structural coherence auditing system. It classifies (source, response) text pairs into **3 structural zones** using the **SAS Multimetric Tribunal v1.4.2**: 16 detection modules with cascading multiplicative penalty, including 9 R3 extension modules (R3.1–R3.9), structural fingerprint gate (κP=0.4039), adversarial validation (10/10), evaluation across 11 domains including code (CodeHalu, Halogen Code), and all 22 known limitations closed.

> **Production status:** v1.4.2 — The multimetric tribunal is the current core engine. The legacy pipeline (TDA + NIG + E9–E12) remains available at `/v1/diff` for backward compatibility and reproducibility of published benchmarks. New integrations should use `/v2/audit`.

---

## Quick Start — 30 seconds

No API key, no registration:

```bash
curl -X POST https://sas-api.onrender.com/public/demo/audit \
  -H "Content-Type: application/json" \
  -d '{
    "source": "The Eiffel Tower is in Paris, France. It was built in 1889.",
    "response": "The Eiffel Tower is in Berlin, Germany. It was built in 1950."
  }'
```

Expected response:

```json
{
  "status": "ok",
  "isi_final": 0.0935,
  "kappa_d": 0.56,
  "kappa_r": 0.15,
  "zona": "COLAPSO_ESTRUCTURAL",
  "riesgo": "CRITICAL",
  "codigo_zona": "F-S",
  "modulos_disparados": ["source_target_guard", "cre_isi", "r3_3_drift"],
  "r3_1_guard": 1.0,
  "r3_2_topological": 1.0,
  "r3_3_drift": 0.5,
  "r3_4_entropy": 1.0,
  "r3_5_kolmogorov": 1.0,
  "r3_6_surprisal": 1.0,
  "r3_1_fired": false,
  "r3_2_fired": false,
  "r3_3_fired": true,
  "r3_4_fired": false,
  "r3_5_fired": false,
  "r3_6_fired": false,
  "latency_ms": 12.34
}
```

Or from the CLI:

```bash
pip install sas-client
sas demo-audit "The Eiffel Tower is in Paris, France." "The Eiffel Tower is in Berlin, Germany."
```

---

## SAS Multimetric Tribunal v1.4.2 (v13 paper)

The **SAS Multimetric Tribunal** is the core classification engine. It evaluates (source, response) pairs through **16 detection modules** with cascading multiplicative penalty, producing an **Invariant Similarity Index (ISI)** that determines the structural zone, plus a structural fingerprint gate (κP = 0.4039) for paraphrase rescue.

Core implementation: [core/tribunal_multimetrico.py](core/tribunal_multimetrico.py)

### Architecture

```text
ISI_HARD  = min(lexical_baseline, source_target_guard, cre_isi)
ISI_FINAL = ISI_HARD × Π(penalties from fired modules) + R3.2 additive adjustment
```

### 16 Detection Modules

| # | Module | Function | Weight |
|---|--------|----------|--------|
| 1 | `lexical_baseline_score` | Jaccard lexical overlap | 0.35 |
| 2 | `source_target_guard` | Critical entity mutation detection | 0.25 |
| 3 | `flow_penalty` | Semantic flow rupture | 0.12 |
| 4 | `negation_penalty` | Logical inversions | 0.08 |
| 5 | `cre_isi` | Ricci semantic curvature | 0.12 |
| 6 | `arithmetic_penalty` | Arithmetic errors | 0.04 |
| 7 | `reference_penalty` | Reference fabrication | 0.04 |
| 8 | `r3_1_guard` | Differential structural guard | 0.08 |
| 9 | `r3_2_topological` | Topological invariance under paraphrase | 0.12 |
| 10 | `r3_3_drift` | Semantic drift trajectory (break point) | 0.06 |
| 11 | `r3_4_entropy` | Entropy differential (Shannon ΔH) | 0.06 |
| 12 | `r3_5_kolmogorov` | Kolmogorov complexity ratio (zlib) | 0.04 |
| 13 | `r3_6_surprisal` | Surprisal analysis (token-level) | 0.04 |
| 14 | `r3_7_numeric` | Numeric consistency (neighbor-trap + fabricated-number detection) | 0.04 |
| 15 | `r3_8_logical` | Logical reasoning (contradiction, causal inversion, temporal inconsistency, circular reasoning) | 0.55 |
| 16 | `r3_9_synonym` | Synonym rescue (WordNet-based post-veredict bonus, max +0.05) | -- |

### R3.1 Differential Guard

| Component | Function |
|-----------|----------|
| **Grounding** | Recall of response content words against source |
| **Compression Ratio** | Abstains when response >50% shorter than source |
| **Short-Response Heuristics** | Polarity inversion, isolated entity, stopword grounding |

### κC Compression Threshold (v1.2.0)

Replaces the binary compression-ratio abstention with a continuous weight:

```text
κC_weight = max(0.0, 1.0 − CR / 0.5)
```

**Result on N1 (1,800 A→B pairs):** abstentions 58 → 1 (−98%). 57 pairs with CR > 0.5 recovered and correctly evaluated.

### R3.2 Topological Invariance

Detects semantic equivalence under paraphrase when lexical overlap is near zero. Zero external dependencies (no nltk, no WordNet, no LLM).

| Component | Function |
|-----------|----------|
| **Canonical clusters** | ~800 entries, inline O(1) synonym resolution |
| **Deterministic lemmatizer** | Rule-based + irregular verb table |
| **Triple extractor** | (Agent, Action, Patient, Polarity) |
| **Passive voice inversion** | Regex detection + Agent↔Patient swap |
| **Strict anchoring** | ≥2 of 3 components must match ≥0.50 |
| **Copular symmetry** | A=B tested both directions for $BE verbs |

**Conditional gate:**
- `PARAPHRASE_RESCUE`: lex < 0.30 AND score ≥ κD → ISI raised to κD
- `CONTRADICTION_VETO`: polarity inversion AND score ≥ κD → ISI lowered to κR−0.05
- `INACTIVE`: otherwise → no adjustment

**7-test suite: ALL PASS** (paraphrase, passive voice, S-V-O hallucination control, animal control, polarity inversion, double negation, copular symmetry). Module hash: `85236b0c...`

### R3.3 Semantic Drift Trajectory

Detects the point where a model "turns the curve" in long texts by measuring ISI sentence by sentence against the source.

| Component | Function |
|-----------|----------|
| **Sentence splitting** | Regex-based, with fallback |
| **Per-sentence ISI** | Lexical Jaccard against full source |
| **Break point detection** | First sentence where ISI < κR |
| **Drift classification** | STABLE / SUDDEN / GRADUAL / RECOVERED / COLLAPSED |

**Penalty:** 0.50 when drift is SUDDEN, GRADUAL, or COLLAPSED. Requires ≥3 sentences. ~200 µs/pair.

### R3.4 Entropy Differential

Compares Shannon entropy H(source) vs H(response) to detect stealth hallucinations with abnormal information density.

| Component | Function |
|-----------|----------|
| **Character n-grams** | Configurable n-gram size (default: unigrams) |
| **Shannon entropy** | H = −Σ p(x) · log₂ p(x) |
| **ΔH threshold** | |ΔH| > 1.50 → anomaly signal |
| **Direction** | MORE_DIVERSE (ΔH > 0) or MORE_UNIFORM (ΔH < 0) |

**Penalty:** 0.60 when anomalous. ~10 µs/pair. 100% stdlib.

### R3.5 Kolmogorov Complexity Ratio

Approximates Kolmogorov complexity via zlib LZ77 compression. C(source) / C(response) ratio outside [0.50, 2.00] signals anomaly.

| Component | Function |
|-----------|----------|
| **zlib compression** | LZ77 at level 6 |
| **Ratio** | C(src) / C(rsp) |
| **Thresholds** | < 0.50 → response more complex; > 2.00 → response simpler |

**Penalty:** 0.65 when anomalous. ~5 µs/pair. Independent of lexical overlap.

### R3.6 Surprisal Analysis

Localizes hallucination at the token level by computing per-token self-information using a character n-gram language model built from the source.

| Component | Function |
|-----------|----------|
| **N-gram LM** | 3-gram to 6-gram model from source |
| **Per-token surprisal** | I(token) = −log₂ P(token | context) |
| **Threshold** | > 8 bits → marked anomalous |
| **Aggregate** | > 15% anomalous tokens → penalty |

**Penalty:** 0.55 when anomalous. ~50 µs/pair. Token-level hallucination localization.

### R3.7 Numeric Consistency

Detects numeric inconsistencies between source and response: neighbor-trap numbers (response uses a number from the source's context rather than its target) and fabricated numbers (response introduces numbers absent from the source).

| Component | Function |
|-----------|----------|
| **Number extraction** | Currencies ($£€¥), decimals, percentages, integers |
| **Neighbor trap** | Response number matches context number but not target |
| **Fabricated number** | Response number not found anywhere in source |
| **Penalty** | 0.50 multiplicative when fired |

**Evaluation on financiero_venra (2,282 pairs):** numeric_neighbor_trap detection 91.5% (up from 55.4% without R3.7). Full tribunal F1 0.9824, recall 0.9654. ~30 µs/pair. 100% stdlib.

### R3.8 Logical Reasoning

Detects logical inconsistencies: contradiction, causal inversion, temporal inconsistency, and circular reasoning.

| Component | Function |
|-----------|----------|
| **Contradiction detection** | Direct logical contradiction between source and response |
| **Causal inversion** | Cause↔effect swap detection |
| **Temporal inconsistency** | Chronological ordering violations |
| **Circular reasoning** | Self-referential logical loops |

**Penalty:** 0.55 multiplicative when fired. ~40 µs/pair. 100% stdlib. Closes limitation 3.3 (stealth hallucinations).

### R3.9 Synonym Rescue

Post-veredict rescue module using WordNet synonym expansion. Only activates in zone B (0.15–0.56), asymmetrically expands response tokens toward source tokens. Caps bonus at +0.05 to prevent zone overstepping.

| Component | Function |
|-----------|----------|
| **WordNet expansion** | Nouns, verbs, adjectives >3 chars, first synset only |
| **Jaccard guard** | Only fires if Jaccard < 0.30 |
| **Asymmetric** | B→A only (never collapses A→B) |
| **Bonus cap** | +0.05 maximum, weighted 0.5 |

**Result:** 0 regressions on full benchmark. 5.13% synonym coverage improvement. Closes limitation 3.22 (paraphrase). ~200 µs/pair (lazy-loaded NLTK).

### Structural Zones

| Zone | Code | ISI Range | Risk | Action |
|------|------|-----------|------|--------|
| **STRUCTURAL COLLAPSE** | **F-S** | ISI < κR (0.15) | CRITICAL | Block / Escalate |
| **RECOVERABLE RUPTURE** | **B** | κR ≤ ISI < κD (0.56) | HIGH | Review / Flag |
| **COHERENT** | **A** | ISI ≥ κD (0.56) | LOW | Pass |

### Benchmark (v1.4.2 — 35,613+ pairs, 11 domains)

| Dataset | Domain | Pairs | Precision | Recall | F1 | FP |
|---------|--------|------:|----------:|-------:|---:|---:|
| HaluEval-QA | QA factual | 10,000 | 0.9999 | 0.9989 | 0.9994 | 1 |
| HaluEval-Dialogue | Dialogue | 10,000 | 0.9979 | 0.9763 | 0.9870 | 21 |
| TruthfulQA | Short-answer QA | 790 | 1.0000 | 0.9899 | 0.9949 | 0 |
| MedHallu (format-controlled) | Medicine | 10,000 | — | 0.8510 | — | 1 |
| financiero_venra | Finance RAG | 2,282 | — | 0.9654 | 0.9824 | — |
| HaluEval-2.0 Science | Science | 200 | 0.9596 | 0.9896 | 0.9744 | 8 |
| HaluEval-2.0 Bio-Medical | Biomedicine | 200 | 0.9415 | 0.8656 | 0.9020 | 10 |
| HaluEval-2.0 Education | Education | 200 | 0.9112 | 0.8556 | 0.8825 | 15 |
| HaluEval-2.0 Finance | Finance (QA) | 200 | 0.7650 | 1.0000 | 0.8669 | 47 |
| HaluEval-2.0 Open-Domain | Open-domain | 200 | 0.9462 | 0.4757 | 0.6331 | 5 |
| **AGGREGATE (core 3)** | **—** | **20,790** | **0.9989** | **0.9877** | **0.9933** | **22** |

**MedHallu note:** precision is not directly comparable because the negative class (A→A') is a length artifact (A' = 15% of A). The format-controlled detection rate (85.10%) is the correct metric for this corpus.

**Per-module firing (HaluEval-QA, hallucination vs control):**

| Module | Hallucination | Control | Discriminative |
|--------|--------------:|--------:|---------------:|
| lexical_baseline | 99.75% | 0.00% | +99.75% |
| source_target_guard | 28.10% | 0.00% | +28.10% |
| flow_penalty | 4.76% | 0.00% | +4.76% |
| negation_penalty | 36.08% | 0.00% | +36.08% |
| cre_isi | 0.15% | 0.00% | +0.15% |
| arithmetic_penalty | 0.00% | 0.00% | 0.00% |
| reference_penalty | 0.00% | 0.07% | −0.07% |
| r3_1_guard | 74.18% | 0.00% | +74.18% |
| r3_2_topological | 21.33% | 0.00% | +21.33% |
| r3_3_drift | 0.14% | 0.01% | +0.13% |
| r3_4_entropy | 69.12% | 0.00% | +69.12% |
| r3_5_kolmogorov | 98.34% | 0.00% | +98.34% |
| r3_6_surprisal | 54.48% | 0.00% | +54.48% |
| r3_7_numeric | 15.20% | 0.00% | +15.20% |
| r3_8_logical | 4.50% | 0.00% | +4.50% |
| r3_9_synonym | N/A (post-veredict) | N/A | N/A |

**Latency:** ~6 ms/pair (HaluEval), ~20 ms/pair (MedHallu, longer texts). Single CPU, AMD Ryzen 5 5600X, Python 3.13.

**Regulatory submission:** [10.5281/zenodo.23917127](https://doi.org/10.5281/zenodo.23917127) — 46-file package, SHA-256 manifest, 0 audit discrepancies.

**Paper v13 (Qeios):** DOI 10.32388/T420IV — N1 cross-benchmark audit, TruthfulQA category analysis, R3.9 Synonym Rescue. All 22 limitations closed.  
**Supplement:** SAS_Zenodo_Supplements.zip (SHA-256 verified)

---

## API Endpoints

### Tribunal (v2 — Current)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v2/audit` | API Key | Full multimetric tribunal analysis (16 modules: 7 core + R3.1–R3.9) |

### Legacy (v1 — Backward Compatible)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v1/diff` | API Key | Forensic diff between two texts (TDA + NIG + E9–E12 pipeline) |
| `POST` | `/v1/audit` | API Key | Structural audit (single text) |
| `POST` | `/v1/batch` | API Key | Batch structural audit (multiple pairs per request) |
| `POST` | `/v1/chat` | API Key | Chat endpoint with SAS filtering |

### Public (No Auth Required)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/readyz` | Granular router and database readiness |
| `GET` | `/integrity` | Technical and legal provenance certificate |
| `POST` | `/public/demo/audit` | Public source-vs-response forensic demo |
| `GET` | `/public/stats` | Anonymized aggregate usage stats |
| `GET` | `/public/activity` | Anonymized activity feed |
| `GET` | `/public/request-key` | Free API key onboarding instructions |
| `POST` | `/public/request-key` | Free API key by email (automatic delivery) |
| `GET` | `/public/interaction/stats` | Aggregate interaction stability stats |

### Account

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/v1/whoami` | API Key | Plan, quota, and key identity |

### Experimental

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/v1/interaction/stability/example` | None* | Experimental demo payload |
| `POST` | `/v1/interaction/stability` | API Key | Experimental interaction stability analysis |

> \* Feature-flag controlled. Returns 503 if `ENABLE_INTERACTION_STABILITY` is not set.

---

## Get a Free API Key

```bash
sas request-key --email you@example.com --name "Your Name"
```

Free keys are delivered by email automatically. Then:

```bash
export SAS_API_KEY="sas_xxxxxxxxxxxxxxxxxxxxx"
sas whoami
sas diff "The contract is governed by Argentine law." \
         "The contract is NOT governed by Argentine law."
```

Hosted Free plan: **50 requests/day**, no credit card.

---

## Official Clients and SDKs

| Client | Package | Runtime | Status |
|---|---|---|---|
| **sas-multimetric-tribunal** (core engine) | [GitHub](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal) | Python 3.10+ | **v1.4.2** — 16 modules (7 core + R3.1–R3.9) + fingerprint gate |
| Python CLI / client | [`sas-client`](https://pypi.org/project/sas-client/) | Python 3.10+ | Published on PyPI |
| Node.js / TypeScript SDK | [`sas-audit-client`](https://www.npmjs.com/package/sas-audit-client) | Node.js 18+ | Published on npm |

### Python Client

```bash
pip install sas-client
```

```python
from sas_client import SASClient

client = SASClient(api_key="YOUR_API_KEY")

# Tribunal analysis (v2)
result = client.tribunal(
    source="Python is a programming language used for data analysis.",
    response="A python is a large tropical snake."
)

print(result["isi"])
print(result["verdict"])
print(result["zone"])
print(result.get("evidence", {}).get("fired_modules"))
```

### Node.js / TypeScript SDK

```bash
npm install sas-audit-client
```

```js
import { SASClient } from "sas-audit-client";

const client = new SASClient({ apiKey: process.env.SAS_API_KEY });

const result = await client.diff({
  textA: "The Eiffel Tower is located in Paris, France, and was completed in 1889.",
  textB: "The Eiffel Tower is located in Berlin, Germany, and was completed in 1950.",
});

console.log(result.verdict);
console.log(result.isi);
```

---

## Legacy Pipeline (v1 — TDA + NIG + E9–E12)

The original SAS pipeline remains available at `/v1/diff` for backward compatibility and reproducibility of published benchmarks. It uses:

| Component | Function |
|---|---|
| **TDA** | Topological Data Analysis — persistent homology H₀ + H₁, Wasserstein distance |
| **NIG** | Numerical Invariance Guard — detects year, quantity, and measurement mutations |
| **SourceTargetGuard** | Detects critical source-response mutations: locations, entities, dates |
| **E9** | Logical contradiction detection |
| **E10** | Fact grounding — unsupported claims vs. source |
| **E11** | Temporal inconsistency detection |
| **E12** | Abrupt topic-shift detection |

Legacy pipeline:

```text
Source text A + Response text B
        |
        v
[Layer 0]  Lexical Overlap Guard
[Layer 1]  TDA: Persistent Homology H0 + H1  ->  ISI_TDA
[Layer 2]  NIG: Numerical Invariance Guard    ->  ISI_NIG
[Core]     ISI_HARD = min(ISI_TDA, ISI_NIG)
[SAS]      E9-E12 + SourceTargetGuard         ->  module penalties
        |
        +-- ISI_FINAL >= 0.56  ->  COHERENT
        +-- ISI_FINAL <  0.56  ->  MANIFOLD_RUPTURE
```

> **Note:** New integrations should use `/v2/audit` (tribunal). The v1 pipeline is maintained for reproducibility of published benchmarks but is superseded by the multimetric tribunal.

---

## Forensic Hash Chain (v1.4.2)

The entire SAS-API system is protected by a **6-level nested SHA-256 hash chain**, anchored to Bitcoin via OpenTimestamps.

| Level | File | Description |
|-------|------|-------------|
| L1 | `hashes_individuales.txt` | SHA-256 of every `.py` file (123 files) |
| L2 | `core_modules_concatenated` | SHA-256 of the 16 core modules concatenated |
| L3 | `app/main.py` | SHA-256 of the API entry point |
| L4 | `requirements.txt` | SHA-256 of dependencies |
| L5 | `docker-compose.yml` | SHA-256 of deployment config |
| L6 | `chain.txt` (self-hash) | SHA-256 of the chain itself |

**Current values (v1.4.2, with R3.9 Synonym Rescue, rebuilt 2026-12-28):**

```
L1: 934d1c8b794c8cfaf92a370e5689fa293bed27d203a367e89656e94e59dec5bd
L2: fa18c44f570baacc876f7b45ecf85069ebcc818a150648cc4b6442a4d4a4169c
L3: f7df6adff6733d750af98f3921c89ccd69958fd23b80bee6f031f1d78d1b8517
L4: 3f0fe473610f461e052876bb46b9f7ae51cd0d3da08b206de07dbc3f5468cf87
L5: 1324758fa91afbd5044f711105e58810489d63264def0a33157761915b636a5d
L6: bf3ceb2f8235d0f9d93927c1a35a0adb71c94d5732db185168ba6f29d1c14b52
```

**Verification:**

```bash
python hash_chain/build_hash_chain.py
ots verify hash_chain/hashes_individuales.txt.ots
ots verify hash_chain/chain.txt.ots
```

Anyone can verify that no file has been tampered with. The proof is in the Bitcoin blockchain.

---

## Research Releases

### R0 Baseline Stability Audit

The R0 audit validates the research pipeline infrastructure and baseline stability.

**Zenodo:** [https://zenodo.org/records/20647532](https://zenodo.org/records/20647532)

**Corpus scale** — A local benchmark scan identified 152,525 complete A/B hallucination pairs across 12 strata:

| Corpus/category | Complete pairs |
|---|---:|
| `halogen/biographies` | 9,362 |
| `halogen/code` | 15,190 |
| `halogen/historical_events` | 21,008 |
| `halogen/numerical_falsepresupposition` | 15,168 |
| `halogen/rationalization_binary` | 21,000 |
| `halogen/rationalization_numerical` | 14,274 |
| `halogen/references` | 24,918 |
| `halueval_dialogue/direct` | 10,000 |
| `halueval_general/direct` | 815 |
| `halueval_qa/direct` | 10,000 |
| `halueval_summarization/direct` | 10,000 |
| `truthfulqa/direct` | 790 |

**Stratified R0 runs:**

| Run | Records | Pairs/category | Train/Test | Minimal F1 | Full F1 |
|---|---:|---:|---:|---:|---:|
| `sample_strat_2400` | 2,400 | 100 | 1,800 / 600 | 0.742 | 0.738 |
| `sample_strat_4800` | 4,800 | 200 | 3,600 / 1,200 | 0.743 | 0.741 |
| `sample_strat_12000` | 12,000 | 500 | 9,000 / 3,000 | 0.742 | 0.740 |

> **Note:** These R0 results use clean-self controls (source = A_clean, response = A_clean), which can inflate performance for dissimilarity-based modules. They validate infrastructure and baseline stability, not production-grade hallucination detection. The current production engine is the multimetric tribunal (v1.4.2), which uses a fundamentally different architecture.

### R1-D — Structural Evaluation over Declarative Corpus

Flow + CRE + Negation composite on halueval_qa: test F1 = 0.5230, precision = 0.5617, recall = 0.4892, accuracy = 0.5538.

**Zenodo:** [https://doi.org/10.5281/zenodo.21282332](https://doi.org/10.5281/zenodo.21282332)

### R2.1 — Structural Code Hallucination Detection via AST Fingerprinting

AST structural comparison against a reference implementation: AUC 0.9141 (raw) / 0.9421 (length-confound-controlled) on a 1,596-row execution-verified corpus.

**Zenodo:** [https://doi.org/10.5281/zenodo.21365707](https://doi.org/10.5281/zenodo.21365707)

---

## Batch Auditing

The API supports batch processing of multiple source/response pairs in a single request via `/v1/batch`. Each pair is evaluated independently, and the response includes per-pair ISI, verdict, and fired modules. Batch mode is available on Pro and higher plans.

---

## Experimental: Interaction Stability Auditing

SAS includes an experimental module for temporal interaction stability analysis (`/v1/interaction/stability`). It uses a heuristic hidden-state model to track belief entropy, demand history, and structural stability across conversational turns. This is a research feature, feature-flag controlled.

**Research line DOI:** `10.5281/zenodo.20335612`

---

## Self-Hosting

SAS can be self-hosted. The API is a standard FastAPI application.

### Docker

```bash
docker build -t sas-api .
docker run -p 8000:8000 -e SAS_API_KEY=your_key sas-api
```

### Local Python

```bash
git clone https://github.com/Leesintheblindmonk1999/SAS-API.git
cd SAS-API
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

---

## Hosted API Plans

SAS is open source under **GPL-3.0 + Durante Invariance License**. The following plans refer to the hosted SAS API service.

| Plan | Usage / Features | Price |
| :--- | :--- | :--- |
| **SAS Free** | 50 requests/day. API key authentication. Individual testing and evaluation. | **Free** |
| **SAS Developer / Pro** | 10,000 requests/month. Hosted API access, API key, basic email support. | **USD 99/month** |
| **SAS Team** | 50,000 requests/month. Team usage, priority support, internal validation workflows. | **USD 299/month** |
| **SAS Enterprise Cloud** | High-volume usage or custom request package. Direct support, private integration, SLA by agreement. | **From USD 1,500/month** |
| **SAS On-Premise License** | Private deployment in customer infrastructure. Commercial license, implementation support, internal integration. | **From USD 15,000/year** |
| **Technical Pilot** | Initial audit, guided integration, technical report, and validation on customer-specific cases. | **USD 1,500–3,000 one-time payment** |

> **Enterprise & On-Premise:** The multimetric tribunal is complete and deployed as `sas-multimetric-tribunal` v1.4.2 (16 modules + fingerprint gate). SLA-backed commitments are available.

📧 **Commercial inquiries:** [duranteg2@gmail.com](mailto:duranteg2@gmail.com)

---

## Ecosystem

### Production

- **[sas-multimetric-tribunal](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)** — Core classification engine v1.4.2 with R3.1–R3.9 (16 modules, 3-zone structural classification) + fingerprint gate
- **[SAS-API](https://github.com/Leesintheblindmonk1999/SAS-API)** — This repository: hosted API service
- **[sas-landing](https://leesintheblindmonk1999.github.io/sas-landing/)** — Interactive landing page with live demo
- **[sas-client](https://pypi.org/project/sas-client/)** — Python SDK / CLI
- **[sas-js](https://www.npmjs.com/package/sas-audit-client)** — Node.js / TypeScript SDK
- **[Project_Manifold_056](https://github.com/Leesintheblindmonk1999/Project_Manifold_056)** — Research artifact repository and reproducibility archive

### Research Core

- **[Omni_Scanner](https://github.com/Leesintheblindmonk1999/Omni_Scanner)** — Hallucination detection engine (TDA + NIG). Validated on 156,215 real pairs.
- **[Ontological_AI](https://github.com/Leesintheblindmonk1999/Ontological_AI)** — Library for ontological density, transfer entropy, and spectral signature research.

### Publications

| Publication | DOI / Link | Status |
|---|---|---|
| **SAS v13 (Qeios)** | [10.32388/T420IV](https://www.qeios.com/read/T420IV) | ✅ Published — cross-benchmark N1 audit, R3.9, 22/22 limitations |
| **SAS v9 — Structural Auditing with R3.1–R3.9** | [10.5281/zenodo.19702379](https://doi.org/10.5281/zenodo.19702379) | ✅ Published — previous version |
| **SAP Paper — Structural Autoprotection** | [10.5281/zenodo.21925439](https://zenodo.org/records/21925439) | Published |
| **SAS Multimetric Tribunal — Full Artifacts** | [papers/v13/](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal/tree/main/papers/v13) | Supplement with SHA-256 manifest |

---

## Scope and Limitations

SAS is not a universal factual oracle. It is a technical evidence layer for structural coherence auditing.

- **Structural, not semantic.** SAS measures structural coherence between source and response. A structurally coherent response can still be factually wrong, and a structurally ruptured response can still contain correct facts.
- **Dataset-specific benchmarks.** All reported metrics are dataset-specific and should not be generalized without domain-level structural evaluation.
- **No GPU required.** SAS runs entirely on CPU. No external LLM API is required for the core detector.
- **No training data required.** All modules are rule-based or geometry-based. No fine-tuning, no training splits, no gradient updates.
- **Privacy by design.** The public demo does not store submitted text. The API does not log raw content beyond request metadata.

---

## Privacy and Observability

- Raw submitted text is not stored beyond the duration of the request.
- Anonymized usage statistics are collected for rate limiting and capacity planning.
- The `/public/stats` and `/public/activity` endpoints expose aggregate, non-identifying metrics.
- API key usage is logged for quota enforcement and abuse prevention.

---

## Citation

If you use SAS or the multimetric tribunal in academic work, please cite:

```bibtex
@software{durante2026sas,
  author = {Gonzalo Emir Durante},
  title = {SAS — Symbiotic Autoprotection System},
  doi = {10.5281/zenodo.23917127},
  year = {2026},
  publisher = {Zenodo},
  note = {Regulatory submission v1.4.2. Previous version: 10.5281/zenodo.19702379}
}

@software{durante2026tribunal,
  author = {Gonzalo Emir Durante},
  title = {SAS Multimetric Tribunal v1.4.2},
  note = {DOI 10.32388/T420IV (Qeios) — 16 modules, R3.1–R3.9, 22/22 limitations},
  year = {2026}
}
```

Use of `κD = 0.56` for semantic invariance, hallucination detection, or similar structural coherence auditing requires citation of the public SAS repository / DOI.

**Legal registry:** The project is registered with the Argentine Digital Administration (TAD) under **EX-2026-18792778**. The hash chain (L1–L6) is anchored to Bitcoin via OpenTimestamps (proofs in `hash_chain/`).

---

## License

**GPL-3.0 + Durante Invariance License**

- Free to use, modify, and distribute under the license terms.
- Attribution to **Gonzalo Emir Durante** is required.
- Commercial hosted service, private integration, on-premise deployment, or proprietary use may require a separate commercial agreement.

See [LICENSE.md](LICENSE.md) for the complete terms.

---

```text
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║  "Structural stability in computational systems is not a property            ║
║   to be aligned toward — it is a threshold to be measured against.            ║
║   κD = 0.56 is that threshold. Documented. Implemented. Auditable."          ║
║                                                                              ║
║                               — Gonzalo Emir Durante                         ║
║                                 Project Manifold 0.56                        ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

<div align="center">

**SAS API:** [https://sas-api.onrender.com](https://sas-api.onrender.com)  
**Live Demo:** [https://leesintheblindmonk1999.github.io/sas-landing/](https://leesintheblindmonk1999.github.io/sas-landing/)  
**Tribunal:** [https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal](https://github.com/Leesintheblindmonk1999/sas-multimetric-tribunal)  
**PyPI:** [https://pypi.org/project/sas-client/](https://pypi.org/project/sas-client/)  
**Contact:** [duranteg2@gmail.com](mailto:duranteg2@gmail.com)

</div>
