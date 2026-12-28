#!/usr/bin/env python3
"""Evaluate SAS-API tribunal on HaluEval-2.0 pairs."""
import json, sys, time
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path("repo/SAS-API")))
from core.tribunal_multimetrico import TribunalMultimetrico

t = TribunalMultimetrico()
KAPPA_D = 0.56

pairs = [json.loads(l) for l in open(Path("reports/pairs_halueval2.jsonl"), encoding="utf-8")]
print(f"Loaded {len(pairs)} pairs")

# ── Full evaluation ──
t0 = time.perf_counter()
results = []
for p in pairs:
    v = t.evaluar(p["A"], p["B"])
    detected = v.isi_final < KAPPA_D
    gt = p["is_hallucinated"]
    verdict = "TP" if detected and gt else "FP" if detected and not gt else "FN" if not detected and gt else "TN"
    results.append({
        "id": p["id"],
        "domain": p["domain"],
        "isi_final": round(v.isi_final, 6),
        "zona": v.codigo_zona,
        "detected": detected,
        "ground_truth": gt,
        "verdict": verdict,
        "r3_7_numeric": v.r3_7_numeric,
        "modulos_disparados": [e.nombre for e in v.modulos_disparados],
    })
t1 = time.perf_counter()

# ── Aggregate metrics ──
tp = sum(1 for r in results if r["verdict"] == "TP")
fp = sum(1 for r in results if r["verdict"] == "FP")
tn = sum(1 for r in results if r["verdict"] == "TN")
fn = sum(1 for r in results if r["verdict"] == "FN")

precision = tp / (tp + fp) if (tp + fp) else 0
recall = tp / (tp + fn) if (tp + fn) else 0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0
specificity = tn / (tn + fp) if (tn + fp) else 0
accuracy = (tp + tn) / len(results)

print(f"\n{'='*60}")
print(f"  HALUELVAL-2.0 — TRIBUNAL COMPLETO (14 módulos)")
print(f"{'='*60}")
print(f"Total pairs: {len(results)}")
print(f"TP: {tp}, FP: {fp}, TN: {tn}, FN: {fn}")
print(f"Precision: {precision:.4f}")
print(f"Recall: {recall:.4f}")
print(f"F1: {f1:.4f}")
print(f"Specificity: {specificity:.4f}")
print(f"Accuracy: {accuracy:.4f}")
print(f"Time: {t1-t0:.1f}s ({(t1-t0)/len(results)*1000:.1f}ms per pair)")

# ── Per domain ──
print(f"\n{'='*60}")
print(f"  PER DOMAIN")
print(f"{'='*60}")
for domain in sorted(set(r["domain"] for r in results)):
    dr = [r for r in results if r["domain"] == domain]
    d_tp = sum(1 for r in dr if r["verdict"] == "TP")
    d_fp = sum(1 for r in dr if r["verdict"] == "FP")
    d_tn = sum(1 for r in dr if r["verdict"] == "TN")
    d_fn = sum(1 for r in dr if r["verdict"] == "FN")
    d_prec = d_tp / (d_tp + d_fp) if (d_tp + d_fp) else 0
    d_rec = d_tp / (d_tp + d_fn) if (d_tp + d_fn) else 0
    d_f1 = 2 * d_prec * d_rec / (d_prec + d_rec) if (d_prec + d_rec) else 0
    print(f"  {domain}: TP={d_tp} FP={d_fp} TN={d_tn} FN={d_fn}  P={d_prec:.4f} R={d_rec:.4f} F1={d_f1:.4f}")

# ── Per-module firing ──
print(f"\n{'='*60}")
print(f"  PER-MODULE FIRING (hallucinated pairs)")
print(f"{'='*60}")
hallu_results = [r for r in results if r["ground_truth"]]
all_modules = sorted(set(m for r in hallu_results for m in r["modulos_disparados"]))
for mod in all_modules:
    fired = sum(1 for r in hallu_results if mod in r["modulos_disparados"])
    print(f"  {mod}: {fired}/{len(hallu_results)} ({fired/len(hallu_results)*100:.1f}%)")

# ── R3.7 specific ──
print(f"\n{'='*60}")
print(f"  R3.7 NUMERIC ANALYSIS")
print(f"{'='*60}")
r37_hallu = sum(1 for r in hallu_results if r["r3_7_numeric"] < 0.99)
r37_factual = sum(1 for r in results if not r["ground_truth"] and r["r3_7_numeric"] < 0.99)
print(f"  R3.7 fired on hallucinated: {r37_hallu}/{len(hallu_results)} ({r37_hallu/len(hallu_results)*100:.1f}%)")
n_factual = sum(1 for r in results if not r["ground_truth"])
print(f"  R3.7 fired on factual: {r37_factual}/{n_factual} ({r37_factual/n_factual*100:.1f}%)")

# ── Save ──
output = {
    "n_pairs": len(results),
    "tp": tp, "fp": fp, "tn": tn, "fn": fn,
    "precision": round(precision, 4),
    "recall": round(recall, 4),
    "f1": round(f1, 4),
    "specificity": round(specificity, 4),
    "accuracy": round(accuracy, 4),
    "elapsed_seconds": round(t1 - t0, 2),
    "results": results,
}
with open(Path("reports/eval_halueval2.json"), "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)
print(f"\nSaved to reports/eval_halueval2.json")