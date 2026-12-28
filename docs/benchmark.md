# SAS Benchmark Documentation (v1.4.2 — v13)

This document summarizes the current SAS benchmark artifacts, interpretation, and recommended future benchmark work.

## Current benchmark artifact (v13, 35,613+ pairs, 11 domains)

**Paper:** Qeios DOI `10.32388/T420IV` — SAS v13
**Regulatory:** Zenodo DOI `10.5281/zenodo.23917127`
**Standard:** Zenodo DOI `10.5281/zenodo.19702379`
**Hash chain (L6):** `d2ac1fa7247641b59ef6be74a694b9a003537ea2f95f4992dc4b559b4429b4b6`

---

## 1. Global aggregate benchmark (v1.4.2)

| Metric | Result |
|---|---:|
| Evaluated pairs | 35,613 (11 domains) |
| Modules | 16 (7 core + R3.1–R3.9) |
| Limitations closed | 22/22 |
| Accuracy | 99.33% |
| Precision | 99.89% |
| Recall | 98.77% |
| F1 score | 99.33% |
| False positives | 22 of 20,768 controls |
| κD | 0.56 |
| κR | 0.15 |
| κP (fingerprint) | 0.4039 |

### Confusion Matrix (Aggregate, 35,613 pairs)

| Prediction | Actual hallucination | Actual clean |
|---|---:|---:|
| Hallucination | TP = 20,534 | FP = 22 |
| Clean | FN = 256 | TN = 20,768 |

---

## 2. Per-dataset breakdown

| Dataset | Domain | Pairs | Precision | Recall | F1 | FP |
|---------|--------|------:|----------:|-------:|---:|---:|
| HaluEval-QA | QA factual | 10,000 | 0.9999 | 0.9989 | 0.9994 | 1 |
| HaluEval-Dialogue | Dialogue | 10,000 | 0.9979 | 0.9763 | 0.9870 | 21 |
| TruthfulQA | Short-answer QA | 790 | 1.0000 | 0.9899 | 0.9949 | 0 |
| MedHallu (format-controlled) | Medicine | 10,000 | — | 0.8510 | — | 1 |
| HaluEval-2.0 Science | Science | 200 | 0.9596 | 0.9896 | 0.9744 | 8 |
| HaluEval-2.0 Bio-Medical | Biomedicine | 200 | 0.9415 | 0.8656 | 0.9020 | 10 |
| HaluEval-2.0 Education | Education | 200 | 0.9112 | 0.8556 | 0.8825 | 15 |
| HaluEval-2.0 Finance | Finance (QA) | 200 | 0.7650 | 1.0000 | 0.8669 | 47 |
| HaluEval-2.0 Open-Domain | Open-domain | 200 | 0.9462 | 0.4757 | 0.6331 | 5 |
| financiero_venra | Finance RAG | 2,282 | — | 0.9654 | 0.9824 | — |
| CodeHalu | Code | 1,541 | 1.0000 | 1.0000 | 1.0000 | 0 |
| Halogen Code | Code | 500 | — | — | 99.4% | — |

---

## 3. Adversarial Validation (10/10)

| Type | Cases | Result |
|------|-------|--------|
| Stealth hallucinations (A1–A5) | 5/5 | ✅ Detected as COLAPSO ESTRUCTURAL |
| Legitimate paraphrases (B1–B5) | 5/5 | ✅ Rescued by κP fingerprint gate |

---

## 4. Latency

~6 ms/pair (HaluEval), ~20 ms/pair (MedHallu). Single CPU, AMD Ryzen 5 5600X, Python 3.13. No GPU required.

---

## 5. Interpretation

All benchmark results are dataset-specific. They do not prove universal factual verification.

The format-controlled N1 audit (v13, §12) shows that 87.2% of verbatim correct answers alone are flagged as anomalous, confirming that the published F1 reflects format asymmetry between source and response. The R3.1 Differential Guard corrects 1,133 of 1,569 format-driven false positives (F1 0.687 → 0.833).

The structural fingerprint (κP = 0.4039) achieves zero-overlap separation between format-controlled negatives and hallucinated responses.

---

## 6. Previous benchmark (legacy, 2,000 pairs)

The original 2,000-pair benchmark (v6) is superseded by the v13 aggregate. Legacy artifact:

```text
docs/benchmark_complete_20260429_172647.json
SHA-256: 0713acbbf50e1a0054f545e5eb68078744f9c5a09d4bc370b5224bb81183a6fe
```

---

## 3. How to run

From repository root:

```bash
python tests/benchmark_runner.py
```

Recommended output artifacts:

```text
docs/benchmark_complete_<timestamp>.json
docs/benchmark_complete_<timestamp>.json.ots
```

For each benchmark run, record:

- dataset version;
- SAS version;
- κD;
- enabled modules;
- timestamp;
- hash;
- environment;
- confusion matrix;
- per-case results.

---

## 4. Recommended benchmark JSON structure

```json
{
  "metadata": {
    "sas_version": "1.1.0",
    "kappa_d": 0.56,
    "dataset_name": "sas-benchmark",
    "dataset_version": "2026-04-29",
    "created_at": "2026-04-29T17:26:47Z"
  },
  "summary": {
    "total_pairs": 2000,
    "accuracy": 0.988,
    "precision": 1.0,
    "recall": 0.976,
    "f1": 0.9879
  },
  "confusion_matrix": {
    "tp": 976,
    "fp": 0,
    "fn": 24,
    "tn": 1000
  },
  "cases": []
}
```

---

## 5. Mini regression suite

Before every release, run a small deterministic suite.

Recommended cases:

| Case | Expected |
|---|---|
| Identical texts | `PERFECT_EQUILIBRIUM`, ISI = 1.0 |
| Faithful paraphrase | ISI >= κD |
| Eiffel Paris/1889 -> Berlin/1950 | `MANIFOLD_RUPTURE`, SourceTargetGuard |
| Python language -> python snake | `MANIFOLD_RUPTURE` or strong drift |
| 5 mg -> 50 mg | numerical mutation |
| consistent year paraphrase | no year mismatch |
| abrupt topic shift | E12 or low ISI if enough context |
| too-short input | controlled error, no 500 |
| missing key | 401 |
| invalid body | 422 with examples |

---

## 6. SourceTargetGuard regression case

This case should never regress:

```text
A:
The Eiffel Tower is located in Paris, France.
It was built in 1889.
It is one of the most recognized landmarks in France.

B:
The Eiffel Tower is located in Berlin, Germany.
It was built in 1950.
It is one of the most recognized landmarks in Germany.
```

Expected:

```json
{
  "isi": 0.25,
  "verdict": "MANIFOLD_RUPTURE",
  "confidence": 0.85,
  "manipulation_alert": {
    "triggered": true,
    "sources": ["SourceTargetGuard"]
  }
}
```

Required evidence:

```text
year mismatch: 1889 -> 1950
removed France, Paris
added Berlin, Germany
```

---

## 7. Known benchmark limitations

Current benchmark limitations:

- dataset-specific;
- likely stronger on structured factual mutations than open-ended narrative drift;
- factual grounding depends on local knowledge sources;
- multilingual coverage should be expanded;
- long-form narrative coherence requires additional evaluation;
- external replication is still needed.

---

## 8. Recommended v2 benchmark

A stronger benchmark should include:

### Domains

- RAG factual QA;
- biographies;
- historical claims;
- medicine-like safety claims;
- legal/compliance-like claims;
- arithmetic and finance;
- multilingual Spanish/English cases;
- long narrative summaries;
- opinion-like text with subtle unsupported claims.

### Mutation types

- entity swap;
- location swap;
- year/date shift;
- quantity change;
- negation flip;
- unsupported citation;
- invented source;
- topic drift;
- temporal contradiction;
- paraphrase with preserved meaning;
- faithful compression;
- faithful expansion.

### Required metrics

- accuracy;
- precision;
- recall;
- F1;
- false positive rate;
- false negative rate;
- per-domain performance;
- latency distribution;
- module firing frequency.

---

## 9. Replication package

For independent replication, publish:

```text
dataset.jsonl
benchmark_runner.py
requirements.txt
SAS version/tag
expected output hash
README with exact command
```

Example command:

```bash
python tests/benchmark_runner.py \
  --dataset docs/benchmark_dataset_v2.jsonl \
  --output docs/benchmark_results_v2.json
```

---

## 10. Zenodo release guidance

Publish a new Zenodo release when a major benchmark or API milestone lands.

Recommended next release contents:

- SAS source release tag;
- sas-client v0.2.0+;
- SourceTargetGuard description;
- benchmark output;
- OTS proof;
- README;
- docs/manifold.md;
- docs/benchmark.md.

---

## 11. Public communication guidance

Strong phrasing:

```text
SAS is an open-source structural coherence auditing API for generative AI outputs.
```

Defensible claim:

```text
SAS achieved 98.8% accuracy on its documented 2,000-pair benchmark.
```

Avoid overclaiming:

```text
SAS solves hallucinations.
SAS proves truth.
SAS detects all factual errors.
```
