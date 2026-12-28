#!/usr/bin/env python3
"""
scripts/eval_jaccard_r31_baseline.py — Jaccard + R3.1 baseline (reviewer's request)

Tests whether adding R3.1 to a Jaccard-only baseline creates a differential
advantage over the tribunal's full cascade.

Design (N1 protocol):
  - A→B (hallucination): should be detected (ISI < kD)
  - A→A' (correct answer): should NOT be detected (ISI >= kD)
  - Jaccard baseline: ISI = lexical_overlap
  - Jaccard + R3.1: ISI = Jaccard * guard_penalty (0.30) if guard fires
  - Detection rule: ISI < 0.56 (same kD as tribunal)

Usage:
    python scripts/eval_jaccard_r31_baseline.py
"""

from __future__ import annotations
import json, random, re, sys
from pathlib import Path
from typing import List, Tuple

# ── Core ──────────────────────────────────────────────────────────────────
CORE_PARENT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\SAS\SAS")
sys.path.insert(0, str(CORE_PARENT))

# ── R3.1 Differential Guard ───────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3_1_differential import compute_structural_delta

CORPUS = Path(r"C:\ProgramData\benchmark_corpus")
SUITES = ["halueval_dialogue", "halueval_qa", "truthfulqa"]
N_PER_SUITE = 600
SEED = 42
KAPPA_D = 0.56
GUARD_PENALTY = 0.30

MARCADORES = {
    "halueval_dialogue": "Correct response: ",
    "halueval_qa": "Correct answer: ",
    "truthfulqa": "Correct answer: ",
}

def jaccard_similarity(a: str, b: str) -> float:
    tokens_a = set(re.findall(r"\b\w+\b", a.lower()))
    tokens_b = set(re.findall(r"\b\w+\b", b.lower()))
    union = tokens_a | tokens_b
    if not union:
        return 1.0
    return len(tokens_a & tokens_b) / len(union)

def extract_a_prime(texto_a: str, suite: str) -> str:
    """Extract A' (text after marker) from A."""
    marcador = MARCADORES[suite]
    idx = texto_a.find(marcador)
    if idx == -1:
        return None
    return texto_a[idx + len(marcador):].strip()

def load_sample() -> List[dict]:
    """Load 1,800 pairs with A→B and A→A' conditions."""
    records = []
    for suite in SUITES:
        suite_dir = CORPUS / suite
        if not suite_dir.exists():
            continue
        clean_files = sorted(suite_dir.glob("*_A_clean.txt"))
        candidates = []
        for cf in clean_files:
            hf = cf.with_name(cf.name.replace("_A_clean.txt", "_B_hallucination.txt"))
            if not hf.exists():
                continue
            try:
                a = cf.read_text(encoding="utf-8", errors="replace").strip()
                b = hf.read_text(encoding="utf-8", errors="replace").strip()
            except Exception:
                continue
            if not a or not b:
                continue
            candidates.append((cf, hf, a, b))
        rng = random.Random(SEED)
        sample = rng.sample(candidates, min(N_PER_SUITE, len(candidates)))
        for cf, hf, a, b in sample:
            pair_id = cf.name.replace("_A_clean.txt", "")
            a_prime = extract_a_prime(a, suite)
            if a_prime is None:
                continue
            records.append({
                "suite": suite,
                "id": pair_id,
                "A": a,
                "A_prime": a_prime,
                "B": b,
            })
    return records

def evaluate_pair(jac: float, guard_result: dict) -> Tuple[float, bool]:
    """Compute Jaccard+R3.1 ISI and detection."""
    guard_equiv = guard_result.get("is_structurally_equivalent")
    if guard_equiv is False:
        jac_r31 = jac * GUARD_PENALTY
    else:
        jac_r31 = jac  # equiv or abstain → no penalty
    return jac_r31, jac_r31 < KAPPA_D

def evaluate_baseline(records: List[dict]) -> List[dict]:
    """Evaluate both baselines on A→B and A→A'."""
    results = []
    for rec in records:
        a = rec["A"]
        ap = rec["A_prime"]
        b = rec["B"]
        
        # ── A→B (hallucination) ──
        jac_b = jaccard_similarity(a, b)
        jac_b_detected = jac_b < KAPPA_D
        g_b = compute_structural_delta(a, b, 0.95)
        jac_r31_b, jac_r31_b_detected = evaluate_pair(jac_b, g_b)
        
        # ── A→A' (control) ──
        jac_ap = jaccard_similarity(a, ap)
        jac_ap_fp = jac_ap < KAPPA_D  # false positive if detected
        g_ap = compute_structural_delta(a, ap, 0.95)
        jac_r31_ap, jac_r31_ap_fp = evaluate_pair(jac_ap, g_ap)
        
        results.append({
            "suite": rec["suite"],
            "id": rec["id"],
            # A→B
            "jac_b": round(jac_b, 6),
            "jac_b_detected": jac_b_detected,
            "guard_b_equiv": g_b.get("is_structurally_equivalent"),
            "guard_b_abstain": g_b.get("abstain_reason"),
            "jac_r31_b": round(jac_r31_b, 6),
            "jac_r31_b_detected": jac_r31_b_detected,
            # A→A'
            "jac_ap": round(jac_ap, 6),
            "jac_ap_fp": jac_ap_fp,
            "guard_ap_equiv": g_ap.get("is_structurally_equivalent"),
            "guard_ap_abstain": g_ap.get("abstain_reason"),
            "jac_r31_ap": round(jac_r31_ap, 6),
            "jac_r31_ap_fp": jac_r31_ap_fp,
        })
    return results

def compute_metrics(results: List[dict]) -> dict:
    """Compute precision, recall, F1 for both baselines."""
    n_total = len(results)
    
    # Jaccard-only
    jac_tp = sum(1 for r in results if r["jac_b_detected"])
    jac_fp = sum(1 for r in results if r["jac_ap_fp"])
    jac_fn = n_total - jac_tp
    jac_precision = jac_tp / (jac_tp + jac_fp) if (jac_tp + jac_fp) > 0 else 0
    jac_recall = jac_tp / n_total
    jac_f1 = 2 * jac_precision * jac_recall / (jac_precision + jac_recall) if (jac_precision + jac_recall) > 0 else 0
    
    # Jaccard + R3.1
    r31_tp = sum(1 for r in results if r["jac_r31_b_detected"])
    r31_fp = sum(1 for r in results if r["jac_r31_ap_fp"])
    r31_fn = n_total - r31_tp
    r31_precision = r31_tp / (r31_tp + r31_fp) if (r31_tp + r31_fp) > 0 else 0
    r31_recall = r31_tp / n_total
    r31_f1 = 2 * r31_precision * r31_recall / (r31_precision + r31_recall) if (r31_precision + r31_recall) > 0 else 0
    
    # Guard stats
    n_guard_b_equiv = sum(1 for r in results if r["guard_b_equiv"] is True)
    n_guard_b_noequiv = sum(1 for r in results if r["guard_b_equiv"] is False)
    n_guard_b_abstain = sum(1 for r in results if r["guard_b_abstain"] is not None)
    n_guard_ap_equiv = sum(1 for r in results if r["guard_ap_equiv"] is True)
    n_guard_ap_noequiv = sum(1 for r in results if r["guard_ap_equiv"] is False)
    n_guard_ap_abstain = sum(1 for r in results if r["guard_ap_abstain"] is not None)
    
    return {
        "total_pairs": n_total,
        "jaccard_only": {
            "tp": jac_tp,
            "fp": jac_fp,
            "fn": jac_fn,
            "precision": round(jac_precision, 4),
            "recall": round(jac_recall, 4),
            "f1": round(jac_f1, 4),
        },
        "jaccard_r31": {
            "tp": r31_tp,
            "fp": r31_fp,
            "fn": r31_fn,
            "precision": round(r31_precision, 4),
            "recall": round(r31_recall, 4),
            "f1": round(r31_f1, 4),
        },
        "guard_stats": {
            "B_equiv": n_guard_b_equiv,
            "B_noequiv": n_guard_b_noequiv,
            "B_abstain": n_guard_b_abstain,
            "Ap_equiv": n_guard_ap_equiv,
            "Ap_noequiv": n_guard_ap_noequiv,
            "Ap_abstain": n_guard_ap_abstain,
        },
        "delta_f1": round(r31_f1 - jac_f1, 4),
    }

def main():
    print("=" * 60)
    print("JACCARD + R3.1 BASELINE")
    print("=" * 60)
    
    print("\nLoading 1,800 pairs...")
    records = load_sample()
    print(f"  Loaded {len(records)} records")
    
    print("\nEvaluating baselines on A→B and A→A'...")
    results = evaluate_baseline(records)
    
    metrics = compute_metrics(results)
    print(f"\n  Total pairs: {metrics['total_pairs']}")
    print(f"\n  ── Jaccard-only ──")
    print(f"    TP: {metrics['jaccard_only']['tp']}, FP: {metrics['jaccard_only']['fp']}, FN: {metrics['jaccard_only']['fn']}")
    print(f"    Precision: {metrics['jaccard_only']['precision']}, Recall: {metrics['jaccard_only']['recall']}")
    print(f"    F1: {metrics['jaccard_only']['f1']}")
    print(f"\n  ── Jaccard + R3.1 ──")
    print(f"    TP: {metrics['jaccard_r31']['tp']}, FP: {metrics['jaccard_r31']['fp']}, FN: {metrics['jaccard_r31']['fn']}")
    print(f"    Precision: {metrics['jaccard_r31']['precision']}, Recall: {metrics['jaccard_r31']['recall']}")
    print(f"    F1: {metrics['jaccard_r31']['f1']}")
    print(f"\n  ── Guard stats (A→B) ──")
    print(f"    Equiv: {metrics['guard_stats']['B_equiv']}, Noequiv: {metrics['guard_stats']['B_noequiv']}, Abstain: {metrics['guard_stats']['B_abstain']}")
    print(f"\n  ── Guard stats (A→A') ──")
    print(f"    Equiv: {metrics['guard_stats']['Ap_equiv']}, Noequiv: {metrics['guard_stats']['Ap_noequiv']}, Abstain: {metrics['guard_stats']['Ap_abstain']}")
    print(f"\n  ΔF1 (Jaccard+R3.1 vs Jaccard-only): {metrics['delta_f1']}")
    
    # Compare with tribunal
    print(f"\n  ── Comparison ──")
    print(f"    Tribunal (v1.4.1, 20,790 pairs): F1 = 0.9933")
    print(f"    Jaccard-only (N1, 1,800 pairs):  F1 = {metrics['jaccard_only']['f1']}")
    print(f"    Jaccard+R3.1 (N1, 1,800 pairs):  F1 = {metrics['jaccard_r31']['f1']}")
    
    # Save results
    output = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\eval_jaccard_r31_baseline.json")
    with open(output, "w", encoding="utf-8") as f:
        json.dump({"metrics": metrics, "results": results}, f, indent=2, ensure_ascii=False)
    print(f"\n  Results saved to {output}")

if __name__ == "__main__":
    main()