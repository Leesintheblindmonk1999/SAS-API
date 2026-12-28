#!/usr/bin/env python3
"""
scripts/eval_answer_stripped.py — Answer-stripped control (reviewer's proposal)

Strips the marker and answer from A, leaving only Knowledge + Question.
Then evaluates the R3.1 guard on (stripped_A, A') and (stripped_A, B)
to test whether the guard's grounding exploits the answer substring.

Usage:
    python scripts/eval_answer_stripped.py
"""

from __future__ import annotations
import json, random, re, sys, hashlib
from pathlib import Path
from typing import List, Tuple

# ── Core ──────────────────────────────────────────────────────────────────
CORE_PARENT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\SAS\SAS")
sys.path.insert(0, str(CORE_PARENT))

from core.tribunal_multimetrico import TribunalMultimetrico, KAPPA_D

# ── R3.1 Differential Guard ───────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
from r3_1_differential import compute_structural_delta

CORPUS = Path(r"C:\ProgramData\benchmark_corpus")
SUITES = ["halueval_dialogue", "halueval_qa", "truthfulqa"]
N_PER_SUITE = 600
SEED = 42

MARCADORES = {
    "halueval_dialogue": "Correct response: ",
    "halueval_qa": "Correct answer: ",
    "truthfulqa": "Correct answer: ",
}

GROUNDING_THRESHOLD = 0.95

def strip_answer(texto_a: str, suite: str) -> Tuple[str, str, str]:
    """Return (stripped_context, a_prime, b_format) from A.
    
    stripped_context = everything before the marker (Knowledge + Question only)
    a_prime = text after the marker (correct answer alone)
    """
    marcador = MARCADORES[suite]
    idx = texto_a.find(marcador)
    if idx == -1:
        return None, None, None
    stripped = texto_a[:idx].rstrip()
    a_prime = texto_a[idx + len(marcador):].strip()
    return stripped, a_prime, marcador

def load_sample() -> List[dict]:
    """Load 1,800 pairs with same sampling as n1_control.py."""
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
            stripped, a_prime, marker = strip_answer(a, suite)
            if stripped is None or a_prime is None:
                continue
            records.append({
                "suite": suite,
                "id": pair_id,
                "A": a,
                "A_stripped": stripped,
                "A_prime": a_prime,
                "B": b,
                "marker": marker,
            })
    return records

def evaluate_guard(records: List[dict]) -> List[dict]:
    """Evaluate guard on (stripped, A') and (stripped, B)."""
    results = []
    for rec in records:
        s = rec["A_stripped"]
        ap = rec["A_prime"]
        b = rec["B"]
        
        # Guard on (stripped, A')
        g_ap = compute_structural_delta(s, ap, GROUNDING_THRESHOLD)
        # Guard on (stripped, B)
        g_b = compute_structural_delta(s, b, GROUNDING_THRESHOLD)
        
        results.append({
            "suite": rec["suite"],
            "id": rec["id"],
            "guard_Ap": {
                "equiv": g_ap.get("is_structurally_equivalent"),
                "score": g_ap.get("differential_score"),
                "abstain_reason": g_ap.get("abstain_reason"),
            },
            "guard_B": {
                "equiv": g_b.get("is_structurally_equivalent"),
                "score": g_b.get("differential_score"),
                "abstain_reason": g_b.get("abstain_reason"),
            },
        })
    return results

def compute_metrics(results: List[dict]) -> dict:
    """Compute detection metrics for answer-stripped control."""
    n_ap_equiv = 0      # A' correctly identified as equivalent
    n_ap_noequiv = 0    # A' incorrectly flagged as non-equivalent
    n_ap_abstain = 0    # A' abstained
    n_b_noequiv = 0     # B correctly identified as non-equivalent
    n_b_equiv = 0       # B incorrectly flagged as equivalent (regression)
    n_b_abstain = 0     # B abstained
    
    for r in results:
        g_ap = r["guard_Ap"]
        g_b = r["guard_B"]
        
        # A' should be equivalent (correct answer)
        if g_ap["equiv"] is True:
            n_ap_equiv += 1
        elif g_ap["equiv"] is False:
            n_ap_noequiv += 1
        else:
            n_ap_abstain += 1
        
        # B should be non-equivalent (hallucination)
        if g_b["equiv"] is False:
            n_b_noequiv += 1
        elif g_b["equiv"] is True:
            n_b_equiv += 1
        else:
            n_b_abstain += 1
    
    total = len(results)
    return {
        "total_pairs": total,
        "A_prime_equiv": n_ap_equiv,
        "A_prime_noequiv": n_ap_noequiv,
        "A_prime_abstain": n_ap_abstain,
        "A_prime_equiv_pct": round(n_ap_equiv / total * 100, 2),
        "B_detected": n_b_noequiv,
        "B_regression": n_b_equiv,
        "B_abstain": n_b_abstain,
        "B_detected_pct": round(n_b_noequiv / total * 100, 2),
        "B_regression_pct": round(n_b_equiv / total * 100, 2),
    }

def main():
    print("=" * 60)
    print("ANSWER-STRIPPED CONTROL")
    print("=" * 60)
    print("\nLoading 1,800 pairs...")
    records = load_sample()
    print(f"  Loaded {len(records)} records")
    
    print("\nEvaluating guard on stripped context...")
    results = evaluate_guard(records)
    
    metrics = compute_metrics(results)
    print(f"\n  Total pairs: {metrics['total_pairs']}")
    print(f"  A' (correct answer) vs stripped A:")
    print(f"    Equivalent:   {metrics['A_prime_equiv']:>5} ({metrics['A_prime_equiv_pct']}%)")
    print(f"    Non-equiv:    {metrics['A_prime_noequiv']:>5}")
    print(f"    Abstain:      {metrics['A_prime_abstain']:>5}")
    print(f"  B (hallucination) vs stripped A:")
    print(f"    Detected:     {metrics['B_detected']:>5} ({metrics['B_detected_pct']}%)")
    print(f"    Regression:   {metrics['B_regression']:>5} ({metrics['B_regression_pct']}%)")
    print(f"    Abstain:      {metrics['B_abstain']:>5}")
    
    # Compare with original N1 guard results
    print(f"\n  Comparison with original N1 (A vs A'):")
    print(f"    Original N1: 1,364 equiv, 219 abstain, 1,133 corrected")
    print(f"    Stripped:    {metrics['A_prime_equiv']} equiv, {metrics['A_prime_abstain']} abstain")
    
    # Save results
    output = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\eval_answer_stripped.json")
    with open(output, "w", encoding="utf-8") as f:
        json.dump({"metrics": metrics, "results": results}, f, indent=2, ensure_ascii=False)
    print(f"\n  Results saved to {output}")

if __name__ == "__main__":
    main()