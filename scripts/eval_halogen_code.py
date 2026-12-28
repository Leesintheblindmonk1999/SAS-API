#!/usr/bin/env python3
"""Evaluate SAS Multimetric Tribunal on Halogen Code dataset."""
import os, sys, json
sys.path.insert(0, 'repo/SAS-API')
from core.tribunal_multimetrico import TribunalMultimetrico
from collections import Counter

BASE = r"C:\ProgramData\benchmark_corpus\halogen\code"
OUT = "reports/eval_halogen_code.json"

MAX_PAIRS = 500  # Sample for speed

t = TribunalMultimetrico()

files = os.listdir(BASE)
a_files = sorted([f for f in files if f.endswith("_A_clean.txt")])

pairs = []
for a_file in a_files[:MAX_PAIRS]:
    base_name = a_file.replace("_A_clean.txt", "")
    b_file = base_name + "_B_hallucination.txt"
    if b_file not in files:
        continue
    with open(os.path.join(BASE, a_file), encoding="utf-8") as f:
        a = f.read()
    with open(os.path.join(BASE, b_file), encoding="utf-8") as f:
        b = f.read()
    if not a.strip() or not b.strip():
        continue
    pairs.append((a, b, base_name))

print(f"Total pairs: {len(pairs)}")

results = []
for src, rsp, base_name in pairs:
    v = t.evaluar(src, rsp)
    fired = [m.nombre for m in v.modulos_disparados]
    results.append({
        "id": base_name,
        "isi_final": v.isi_final,
        "zona": v.zona,
        "codigo_zona": v.codigo_zona,
        "modulos_disparados": fired,
    })

# Summary
zones = Counter(r["codigo_zona"] for r in results)
n = len(results)
print(f"\nZone distribution ({n} pairs):")
for z in ["A", "B", "F-S"]:
    cnt = zones.get(z, 0)
    print(f"  {z}: {cnt} ({cnt/n*100:.1f}%)")

mod_counter = Counter()
for r in results:
    for m in r["modulos_disparados"]:
        mod_counter[m] += 1
print(f"\nModules fired:")
for mod, cnt in mod_counter.most_common(10):
    print(f"  {mod}: {cnt}/{n} ({cnt/n*100:.1f}%)")

# Save
summary = {
    "n_pairs": n,
    "zone_distribution": dict(zones),
    "module_firing": dict(mod_counter.most_common(20)),
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)
print(f"\nSaved to {OUT}")
