#!/usr/bin/env python3
"""
Sweep R3.1 grounding threshold on N1 with 50/50 held-out split.
Split IDs stratified by suite. Sweep on tuning half, report on test half.
"""

import json
import random
from pathlib import Path
from collections import Counter

SEED = 42
random.seed(SEED)

# Load guard audit data
audit_path = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\audit_n1_guard_v3_20261013_123506.json")
data = json.loads(audit_path.read_text(encoding="utf-8"))
results = data["resultados"]

# Build per-ID lookup: (suite, id, condition) -> entry
by_id = {}
for r in results:
    key = (r["suite"], r["id"], r["condicion"])
    by_id[key] = r

# Get unique (suite, id) pairs
pairs = set()
for r in results:
    pairs.add((r["suite"], r["id"]))
pairs = sorted(pairs)  # deterministic

# Group by suite
by_suite = {}
for s, i in pairs:
    by_suite.setdefault(s, []).append(i)

# Split 50/50 per suite
tune_ids = set()
test_ids = set()
for suite, ids in by_suite.items():
    random.shuffle(ids)
    mid = len(ids) // 2
    for i in ids[:mid]:
        tune_ids.add((suite, i))
    for i in ids[mid:]:
        test_ids.add((suite, i))

print(f"Tuning: {len(tune_ids)} pairs")
print(f"Test:   {len(test_ids)} pairs")

# Conditions for evaluation
POS_COND = "A_B"      # positive: hallucinated
NEG_COND = "A_Ap"     # negative: correct answer alone

def compute_f1_equiv(results_subset):
    """Compute F1 using con_guard.zona == 'A' (matches paper's methodology).
    
    The paper counts 'equiv' as entries where the tribunal's final zone
    after applying the guard is Zone A (coherent). This is stored in
    con_guard.zona, NOT in guard.equiv (which is the guard's internal opinion).
    """
    tp = fp = fn = tn = 0
    for r in results_subset:
        cond = r["condicion"]
        con_guard = r["con_guard"]
        zona = con_guard["zona"]
        equiv = (zona == "A")
        
        if cond == POS_COND:
            # A_B: hallucinated. Zone A = missed detection (FN)
            if equiv:
                fn += 1
            else:
                tp += 1
        elif cond == NEG_COND:
            # A_Ap: correct answer alone. Zone A = correct identification (TN)
            if equiv:
                tn += 1
            else:
                fp += 1
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1}

def compute_f1_sweep(results_subset, threshold):
    """Compute F1 for a threshold sweep.
    
    Re-computes equiv from (score >= threshold) AND NOT abstain.
    This is used for the sweep only; the baseline uses guard.equiv.
    """
    tp = fp = fn = tn = 0
    for r in results_subset:
        cond = r["condicion"]
        guard = r["guard"]
        score = guard["score"]
        abstain = guard.get("abstain_reason") is not None
        
        # Guard verdict: equiv if score >= threshold AND not abstain
        guard_equiv = (score >= threshold) and not abstain
        
        if cond == POS_COND:
            if guard_equiv:
                fn += 1
            else:
                tp += 1
        elif cond == NEG_COND:
            if guard_equiv:
                tn += 1
            else:
                fp += 1
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1}

# Filter results by ID set
def filter_by_ids(results, id_set):
    return [r for r in results if (r["suite"], r["id"]) in id_set]

tune_results = filter_by_ids(results, tune_ids)
test_results = filter_by_ids(results, test_ids)

print(f"\nTuning: {len(tune_results)} entries ({Counter(r['condicion'] for r in tune_results)})")
print(f"Test:   {len(test_results)} entries ({Counter(r['condicion'] for r in test_results)})")

# Baseline: compute F1 using guard.equiv directly (matches paper)
baseline_tune = compute_f1_equiv(tune_results)
baseline_test = compute_f1_equiv(test_results)
print(f"\n=== BASELINE (guard.equiv, matches paper) ===")
print(f"Tuning: F1={baseline_tune['f1']:.4f} (TP={baseline_tune['tp']}, FP={baseline_tune['fp']}, FN={baseline_tune['fn']}, TN={baseline_tune['tn']})")
print(f"Test:   F1={baseline_test['f1']:.4f} (TP={baseline_test['tp']}, FP={baseline_test['fp']}, FN={baseline_test['fn']}, TN={baseline_test['tn']})")

# Sweep thresholds on tuning
print(f"\n{'Threshold':>10} {'TP':>6} {'FP':>6} {'FN':>6} {'Prec':>7} {'Rec':>7} {'F1':>7}")
print("-" * 55)

best_f1 = -1
best_threshold = None
best_tune = None

for t in range(50, 100):
    thresh = t / 100.0
    m = compute_f1_sweep(tune_results, thresh)
    flag = " <<<" if m["f1"] > best_f1 else ""
    if m["f1"] > best_f1:
        best_f1 = m["f1"]
        best_threshold = thresh
        best_tune = m
    print(f"{thresh:>8.2f}  {m['tp']:>5} {m['fp']:>5} {m['fn']:>5} {m['precision']:>6.4f} {m['recall']:>6.4f} {m['f1']:>6.4f}{flag}")

print(f"\n=== OPTIMAL (TUNING) ===")
print(f"Threshold: {best_threshold}")
print(f"F1: {best_f1:.4f}")
print(f"TP: {best_tune['tp']}, FP: {best_tune['fp']}, FN: {best_tune['fn']}, TN: {best_tune['tn']}")
print(f"Precision: {best_tune['precision']:.4f}, Recall: {best_tune['recall']:.4f}")

# Evaluate on test at optimal threshold
test_metrics = compute_f1_sweep(test_results, best_threshold)
print(f"\n=== TEST (held-out) at threshold {best_threshold} ===")
print(f"F1: {test_metrics['f1']:.4f}")
print(f"TP: {test_metrics['tp']}, FP: {test_metrics['fp']}, FN: {test_metrics['fn']}, TN: {test_metrics['tn']}")
print(f"Precision: {test_metrics['precision']:.4f}, Recall: {test_metrics['recall']:.4f}")

# Also evaluate at 0.95 on test for comparison
test_95 = compute_f1_sweep(test_results, 0.95)
print(f"\n=== TEST at threshold 0.95 (original) ===")
print(f"F1: {test_95['f1']:.4f}")
print(f"TP: {test_95['tp']}, FP: {test_95['fp']}, FN: {test_95['fn']}, TN: {test_95['tn']}")
print(f"Precision: {test_95['precision']:.4f}, Recall: {test_95['recall']:.4f}")

# Save results
output = {
    "seed": SEED,
    "n_tune": len(tune_ids),
    "n_test": len(test_ids),
    "baseline_tune": baseline_tune,
    "baseline_test": baseline_test,
    "optimal_threshold": best_threshold,
    "tuning": best_tune,
    "test_at_optimal": test_metrics,
    "test_at_095": test_95,
}
out_path = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\sweep_threshold_split.json")
out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
print(f"\nSaved to {out_path}")