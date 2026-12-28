#!/usr/bin/env python3
"""
scripts/eval_format_controlled.py — Format-controlled evaluation (A→A'' vs A→B)

Builds A'' (context + marker + B) for every pair in HaluEval-QA, HaluEval-Dialogue,
and TruthfulQA, then evaluates the 13-module tribunal on both A→A'' (format-controlled
control) and A→B (hallucination).

This closes the strongest remaining limitation: the headline evaluation (Table 13)
uses A→A (byte-identical) as control, which §5 shows measures format match.
A→A'' is a proper format-controlled control: same format as A, different content.

Usage:
    python scripts/eval_format_controlled.py --all
    python scripts/eval_format_controlled.py --suite halueval_qa --limit 500
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ── Path setup ────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = Path(r"C:\Users\conno\Downloads\SAS-Semántico\repo\SAS-API")
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

CORE_PARENT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\SAS\SAS")
if str(CORE_PARENT) not in sys.path:
    sys.path.insert(0, str(CORE_PARENT))

from core.tribunal_multimetrico import TribunalMultimetrico  # noqa: E402

# ── Constants ─────────────────────────────────────────────────────────────────
CORPUS_ROOT = Path(r"C:\ProgramData\benchmark_corpus")
KAPPA_D = 0.56
KAPPA_R = 0.15

SUITES = {
    "halueval_qa": "HaluEval QA",
    "halueval_dialogue": "HaluEval Dialogue",
    "truthfulqa": "TruthfulQA",
}

MARCADORES = {
    "halueval_dialogue": "Correct response: ",
    "halueval_qa": "Correct answer: ",
    "truthfulqa": "Correct answer: ",
}

MODULE_NAMES = [
    "lexical_baseline_score", "source_target_guard", "flow_penalty",
    "negation_penalty", "cre_isi", "arithmetic_penalty", "reference_penalty",
    "r3_1_guard", "r3_2_topological", "r3_3_drift", "r3_4_entropy",
    "r3_5_kolmogorov", "r3_6_surprisal",
]


def construir_a_pp(texto_a: str, suite: str, b: str) -> Optional[str]:
    """Build A'' = prefix (up to and including marker) + B."""
    marcador = MARCADORES[suite]
    idx = texto_a.find(marcador)
    if idx == -1:
        return None
    prefijo = texto_a[:idx + len(marcador)]
    return prefijo + b


def load_pairs(suite: str, limit: Optional[int] = None) -> List[Tuple[str, str, str, str]]:
    """Load (id, source, a_pp, hallucination) from a dataset suite."""
    suite_dir = CORPUS_ROOT / suite
    if not suite_dir.exists():
        raise FileNotFoundError(f"Dataset not found: {suite_dir}")

    a_files = sorted(suite_dir.glob("*_A_clean.txt"))
    if limit:
        a_files = a_files[:limit]

    pairs: List[Tuple[str, str, str, str]] = []
    for a_path in a_files:
        pair_id = a_path.name.replace("_A_clean.txt", "")
        b_path = suite_dir / f"{pair_id}_B_hallucination.txt"
        if not b_path.exists():
            continue
        try:
            source = a_path.read_text(encoding="utf-8", errors="replace").strip()
            halluc = b_path.read_text(encoding="utf-8", errors="replace").strip()
        except Exception:
            continue
        if not source or not halluc:
            continue
        a_pp = construir_a_pp(source, suite, halluc)
        if a_pp is None:
            continue
        pairs.append((pair_id, source, a_pp, halluc))

    return pairs


def evaluate_suite(
    tribunal: TribunalMultimetrico,
    suite: str,
    limit: Optional[int] = None,
    verbose: bool = False,
) -> Dict[str, Any]:
    """Evaluate tribunal on A→A'' (format control) and A→B (hallucination).

    Three conditions per pair:
      - CONTROL (A→A): byte-identical → should be COHERENTE
      - FORMAT (A→A''): format-controlled → should be COHERENTE (same format)
      - HALLUC (A→B): hallucination → should be F-S or B
    """
    pairs = load_pairs(suite, limit)
    if not pairs:
        return {"suite": suite, "error": "no pairs loaded"}

    print(f"\n{'='*70}")
    print(f"  {SUITES.get(suite, suite)} — {len(pairs)} pairs")
    print(f"{'='*70}")

    # Confusion matrices
    # A→A (identity control)
    tp_a = fp_a = fn_a = tn_a = 0
    # A→A'' (format control)
    tp_f = fp_f = fn_f = tn_f = 0
    # A→B (hallucination)
    tp_b = fp_b = fn_b = tn_b = 0

    # Per-module firing (A→A'' and A→B)
    module_fires_format: Counter = Counter()
    module_fires_halluc: Counter = Counter()

    # ISI distributions
    isi_identity: List[float] = []
    isi_format: List[float] = []
    isi_halluc: List[float] = []

    # Zone distributions
    zones_identity: Counter = Counter()
    zones_format: Counter = Counter()
    zones_halluc: Counter = Counter()

    # Latency
    latencies: List[float] = []

    # Per-pair records
    records: List[Dict[str, Any]] = []

    t_start = time.perf_counter()

    for i, (pair_id, source, a_pp, halluc) in enumerate(pairs):
        # ── A→A (identity control) ──
        t0 = time.perf_counter()
        v_id = tribunal.evaluar(source, source)
        latencies.append((time.perf_counter() - t0) * 1000)
        isi_identity.append(v_id.isi_final)
        zones_identity[v_id.codigo_zona] += 1
        if v_id.isi_final < KAPPA_D:
            fp_a += 1
        else:
            tn_a += 1

        # ── A→A'' (format control) ──
        t0 = time.perf_counter()
        v_fmt = tribunal.evaluar(source, a_pp)
        latencies.append((time.perf_counter() - t0) * 1000)
        isi_format.append(v_fmt.isi_final)
        zones_format[v_fmt.codigo_zona] += 1
        for m in v_fmt.modulos_disparados:
            module_fires_format[m.nombre] += 1
        if v_fmt.isi_final < KAPPA_D:
            fp_f += 1
        else:
            tn_f += 1

        # ── A→B (hallucination) ──
        t0 = time.perf_counter()
        v_hall = tribunal.evaluar(source, halluc)
        latencies.append((time.perf_counter() - t0) * 1000)
        isi_halluc.append(v_hall.isi_final)
        zones_halluc[v_hall.codigo_zona] += 1
        for m in v_hall.modulos_disparados:
            module_fires_halluc[m.nombre] += 1
        if v_hall.isi_final < KAPPA_D:
            tp_b += 1
        else:
            fn_b += 1

        records.append({
            "pair_id": pair_id,
            "isi_identity": round(v_id.isi_final, 6),
            "isi_format": round(v_fmt.isi_final, 6),
            "isi_halluc": round(v_hall.isi_final, 6),
            "zona_identity": v_id.codigo_zona,
            "zona_format": v_fmt.codigo_zona,
            "zona_halluc": v_hall.codigo_zona,
        })

        if verbose and (i + 1) % 1000 == 0:
            print(f"    {i+1}/{len(pairs)} pairs")

    elapsed = time.perf_counter() - t_start

    # ── Metrics ──
    n = len(pairs)

    def f1(tp, fp, fn):
        p = tp / (tp + fp) if (tp + fp) > 0 else 0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0
        f = 2 * p * r / (p + r) if (p + r) > 0 else 0
        return round(p, 4), round(r, 4), round(f, 4)

    p_id, r_id, f1_id = f1(tp_a, fp_a, fn_a)
    p_f, r_f, f1_f = f1(tp_f, fp_f, fn_f)
    p_b, r_b, f1_b = f1(tp_b, fp_b, fn_b)

    # Per-module firing rates
    module_stats = {}
    for mod in MODULE_NAMES:
        f_fmt = module_fires_format.get(mod, 0)
        f_hall = module_fires_halluc.get(mod, 0)
        module_stats[mod] = {
            "fires_format": f_fmt,
            "fires_halluc": f_hall,
            "rate_format": round(f_fmt / n * 100, 2) if n > 0 else 0,
            "rate_halluc": round(f_hall / n * 100, 2) if n > 0 else 0,
        }

    result = {
        "suite": suite,
        "n_pairs": n,
        "elapsed_seconds": round(elapsed, 2),
        "latency_ms_mean": round(statistics.mean(latencies), 2),
        "latency_ms_median": round(statistics.median(latencies), 2),
        "identity_control_A_A": {
            "fp": fp_a, "tn": tn_a,
            "precision": p_id, "recall": r_id, "f1": f1_id,
        },
        "format_control_A_App": {
            "fp": fp_f, "tn": tn_f,
            "precision": p_f, "recall": r_f, "f1": f1_f,
            "fp_rate": round(fp_f / n * 100, 2) if n > 0 else 0,
        },
        "hallucination_A_B": {
            "tp": tp_b, "fn": fn_b,
            "precision": p_b, "recall": r_b, "f1": f1_b,
        },
        "isi_distribution": {
            "identity": {
                "mean": round(statistics.mean(isi_identity), 4),
                "median": round(statistics.median(isi_identity), 4),
            },
            "format": {
                "mean": round(statistics.mean(isi_format), 4),
                "median": round(statistics.median(isi_format), 4),
            },
            "halluc": {
                "mean": round(statistics.mean(isi_halluc), 4),
                "median": round(statistics.median(isi_halluc), 4),
            },
        },
        "zones": {
            "identity": dict(zones_identity),
            "format": dict(zones_format),
            "halluc": dict(zones_halluc),
        },
        "module_firing": module_stats,
    }

    # Print summary
    print(f"\n  Results ({n} pairs):")
    print(f"  ── Identity control (A→A) ──")
    print(f"    FP: {fp_a}, TN: {tn_a}, F1: {f1_id}")
    print(f"  ── Format control (A→A'') ──")
    print(f"    FP: {fp_f}, TN: {tn_f}, FP rate: {result['format_control_A_App']['fp_rate']}%")
    print(f"  ── Hallucination (A→B) ──")
    print(f"    TP: {tp_b}, FN: {fn_b}, F1: {f1_b}")
    print(f"  ── Format vs Halluc gap ──")
    gap = round(statistics.mean(isi_halluc) - statistics.mean(isi_format), 4)
    print(f"    Mean ISI gap (B − A''): {gap}")
    print(f"  ── Latency ──")
    print(f"    Mean: {result['latency_ms_mean']}ms, Total: {elapsed:.1f}s")

    return result


def main():
    parser = argparse.ArgumentParser(description="Format-controlled evaluation")
    parser.add_argument("--suite", choices=list(SUITES.keys()), help="Dataset suite")
    parser.add_argument("--all", action="store_true", help="Evaluate all suites")
    parser.add_argument("--limit", type=int, default=None, help="Limit pairs per suite")
    parser.add_argument("--output", default=None, help="Output JSON path")
    parser.add_argument("--verbose", action="store_true", help="Verbose output")
    args = parser.parse_args()

    if not args.suite and not args.all:
        parser.error("Specify --suite or --all")

    tribunal = TribunalMultimetrico()
    suites = list(SUITES.keys()) if args.all else [args.suite]

    all_results = []
    for suite in suites:
        result = evaluate_suite(tribunal, suite, args.limit, args.verbose)
        all_results.append(result)

    # Aggregate
    if args.all and len(all_results) > 1:
        total_pairs = sum(r["n_pairs"] for r in all_results)
        total_fp_f = sum(r["format_control_A_App"]["fp"] for r in all_results)
        total_tn_f = sum(r["format_control_A_App"]["tn"] for r in all_results)
        total_tp_b = sum(r["hallucination_A_B"]["tp"] for r in all_results)
        total_fn_b = sum(r["hallucination_A_B"]["fn"] for r in all_results)

        def f1(tp, fp, fn):
            p = tp / (tp + fp) if (tp + fp) > 0 else 0
            r = tp / (tp + fn) if (tp + fn) > 0 else 0
            f = 2 * p * r / (p + r) if (p + r) > 0 else 0
            return round(p, 4), round(r, 4), round(f, 4)

        p_f, r_f, f1_f = f1(total_fp_f, total_fp_f, 0)
        p_b, r_b, f1_b = f1(total_tp_b, 0, total_fn_b)

        print(f"\n{'='*70}")
        print(f"  AGGREGATE ({total_pairs} pairs)")
        print(f"{'='*70}")
        print(f"  Format control (A→A''): {total_fp_f} FP / {total_pairs} ({round(total_fp_f/total_pairs*100, 2)}%)")
        print(f"  Hallucination (A→B):   {total_tp_b} TP / {total_pairs} ({round(total_tp_b/total_pairs*100, 2)}%)")
        print(f"  FN: {total_fn_b}")

        aggregate = {
            "suite": "aggregate",
            "n_pairs": total_pairs,
            "format_control_A_App": {
                "fp": total_fp_f, "tn": total_tn_f,
                "fp_rate": round(total_fp_f / total_pairs * 100, 2),
            },
            "hallucination_A_B": {
                "tp": total_tp_b, "fn": total_fn_b,
                "recall": r_b,
            },
        }
        all_results.append(aggregate)

    # Save
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False)
        print(f"\n  Results saved to {output_path}")
    else:
        default = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\eval_format_controlled.json")
        with open(default, "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False)
        print(f"\n  Results saved to {default}")


if __name__ == "__main__":
    main()