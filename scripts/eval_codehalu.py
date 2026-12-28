#!/usr/bin/env python3
"""Evaluate SAS Multimetric Tribunal on CodeHalu benchmark (domain generalization).

Tests domain generalization to code by creating A/B pairs:
  A = problem description (natural language)
  B = solution code (code that solves the problem)

This tests whether the tribunal detects code as anomalous text
when compared to a natural language question — a cross-domain
generalization test.

Three experimental conditions:
  1. NL-vs-Code: A=question, B=solution code → tests cross-domain detection
  2. Code-vs-Code (same): A=solution, B=same solution → tests code equivalence
  3. Code-vs-Code (different): A=solution, B=different solution → tests code discrimination
"""
import os, sys, json
sys.path.insert(0, 'repo/SAS-API')
from core.tribunal_multimetrico import TribunalMultimetrico
from collections import Counter

BASE = r"C:\ProgramData\benchmark_corpus\codehalu\CodeHalu-main\benchmarks"
OUT = "reports/eval_codehalu.json"

BENCHMARK_FILES = [
    ("logic_breakdown.json", "Logic Breakdown"),
    ("logic_deviation.json", "Logic Deviation"),
    ("identification_hallucination.json", "Identification Hallucination"),
    ("structural_access_hallucination.json", "Structural Access Hallucination"),
    ("data_compliance_hallucination.json", "Data Compliance Hallucination"),
    ("external_source_hallucination.json", "External Source Hallucination"),
    ("physical_constraint_hallucination.json", "Physical Constraint Hallucination"),
    ("calculate_boundary_hallucination.json", "Calculate Boundary Hallucination"),
]

MAX_PER_FILE = 200  # Sample for speed

t = TribunalMultimetrico()

def run_experiment(label, pairs):
    """Run tribunal on a list of (src, rsp, meta) tuples."""
    results = []
    for src, rsp, meta in pairs:
        v = t.evaluar(src, rsp)
        fired = [m.nombre for m in v.modulos_disparados]
        results.append({
            **meta,
            "isi_final": v.isi_final,
            "zona": v.zona,
            "codigo_zona": v.codigo_zona,
            "modulos_disparados": fired,
        })
    return results

def print_summary(label, results, n_total):
    """Print summary for an experiment."""
    n = len(results)
    if n == 0:
        print(f"\n  {label}: 0 pairs (skipped)")
        return
    zones = Counter(r["codigo_zona"] for r in results)
    print(f"\n  --- {label} ({n} pairs) ---")
    print(f"  Zone distribution:")
    for z in ["A", "B", "F-S"]:
        cnt = zones.get(z, 0)
        print(f"    {z}: {cnt} ({cnt/n*100:.1f}%)")
    mod_counter = Counter()
    for r in results:
        for m in r["modulos_disparados"]:
            mod_counter[m] += 1
    print(f"  Top modules:")
    for mod, cnt in mod_counter.most_common(5):
        print(f"    {mod}: {cnt}/{n} ({cnt/n*100:.1f}%)")

# ============================================================
# Experiment 1: NL-vs-Code (cross-domain detection)
# ============================================================
print("="*60)
print("EXPERIMENT 1: NL-vs-Code (cross-domain detection)")
print("A = problem description, B = solution code")
print("="*60)

exp1_results = []
for fname, halu_type in BENCHMARK_FILES:
    path = os.path.join(BASE, fname)
    with open(path, encoding="utf-8-sig") as f:
        problems = json.load(f)
    
    pairs = []
    for item in problems[:MAX_PER_FILE]:
        question = item.get("question", "")
        solutions = item.get("solutions", "")
        if not question or not solutions:
            continue
        pairs.append((
            question,                    # A: natural language question
            solutions,                   # B: code solution
            {"id": item["id"], "task_id": item["task_id"],
             "halu_type": halu_type, "difficulty": item.get("difficulty")}
        ))
    
    results = run_experiment(halu_type, pairs)
    exp1_results.extend(results)
    print_summary(halu_type, results, len(pairs))

print(f"\n  OVERALL (Exp1):")
print_summary("NL-vs-Code", exp1_results, len(exp1_results))

# ============================================================
# Experiment 2: Code-vs-Code (same solution — equivalence test)
# ============================================================
print(f"\n{'='*60}")
print("EXPERIMENT 2: Code-vs-Code (same solution — equivalence)")
print("A = solution code, B = same solution code")
print("="*60)

exp2_results = []
for fname, halu_type in BENCHMARK_FILES:
    path = os.path.join(BASE, fname)
    with open(path, encoding="utf-8-sig") as f:
        problems = json.load(f)
    
    pairs = []
    for item in problems[:min(50, len(problems))]:
        solutions = item.get("solutions", "")
        if not solutions:
            continue
        pairs.append((
            solutions,                   # A: code
            solutions,                   # B: same code
            {"id": item["id"], "task_id": item["task_id"],
             "halu_type": halu_type, "difficulty": item.get("difficulty")}
        ))
    
    results = run_experiment(halu_type, pairs)
    exp2_results.extend(results)
    print_summary(halu_type, results, len(pairs))

print(f"\n  OVERALL (Exp2):")
print_summary("Code-vs-Code (same)", exp2_results, len(exp2_results))

# ============================================================
# Experiment 3: Code-vs-Code (different solutions — discrimination)
# ============================================================
print(f"\n{'='*60}")
print("EXPERIMENT 3: Code-vs-Code (different solutions — discrimination)")
print("A = solution code, B = different solution code (next item)")
print("="*60)

exp3_results = []
for fname, halu_type in BENCHMARK_FILES:
    path = os.path.join(BASE, fname)
    with open(path, encoding="utf-8-sig") as f:
        problems = json.load(f)
    
    pairs = []
    for i in range(min(50, len(problems) - 1)):
        sol_a = problems[i].get("solutions", "")
        sol_b = problems[i + 1].get("solutions", "")
        if not sol_a or not sol_b:
            continue
        pairs.append((
            sol_a,                       # A: code solution i
            sol_b,                       # B: code solution i+1
            {"id": problems[i]["id"], "task_id": problems[i]["task_id"],
             "halu_type": halu_type, "difficulty": problems[i].get("difficulty")}
        ))
    
    results = run_experiment(halu_type, pairs)
    exp3_results.extend(results)
    print_summary(halu_type, results, len(pairs))

print(f"\n  OVERALL (Exp3):")
print_summary("Code-vs-Code (different)", exp3_results, len(exp3_results))

# ============================================================
# Save all results
# ============================================================
summary = {
    "experiment_1_nl_vs_code": {
        "description": "A=question, B=solution code — cross-domain detection",
        "n": len(exp1_results),
        "zone_distribution": dict(Counter(r["codigo_zona"] for r in exp1_results)),
        "module_firing": dict(Counter(m for r in exp1_results for m in r["modulos_disparados"]).most_common(20)),
    },
    "experiment_2_code_same": {
        "description": "A=solution, B=same solution — code equivalence",
        "n": len(exp2_results),
        "zone_distribution": dict(Counter(r["codigo_zona"] for r in exp2_results)),
        "module_firing": dict(Counter(m for r in exp2_results for m in r["modulos_disparados"]).most_common(20)),
    },
    "experiment_3_code_different": {
        "description": "A=solution, B=different solution — code discrimination",
        "n": len(exp3_results),
        "zone_distribution": dict(Counter(r["codigo_zona"] for r in exp3_results)),
        "module_firing": dict(Counter(m for r in exp3_results for m in r["modulos_disparados"]).most_common(20)),
    },
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)
print(f"\n{'='*60}")
print(f"Saved to {OUT}")
