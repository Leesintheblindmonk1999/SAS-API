#!/usr/bin/env python3
"""Evaluate tribunal on financiero_venra pairs."""
import json, sys, time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = Path(r"C:\Users\conno\Downloads\SAS-Semántico\repo\SAS-API")
CORE_PARENT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\SAS\SAS")
for p in [REPO_DIR, CORE_PARENT]:
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from core.tribunal_multimetrico import TribunalMultimetrico

KAPPA_D = 0.56
PAIRS = Path(r'C:\Users\conno\Downloads\SAS-Semántico\reports\pairs_venra.jsonl')
OUT = Path(r'C:\Users\conno\Downloads\SAS-Semántico\reports\eval_venra.json')

tribunal = TribunalMultimetrico()

# Load pairs
pairs = []
with open(PAIRS) as f:
    for line in f:
        pairs.append(json.loads(line.strip()))

print(f'Loaded {len(pairs)} pairs')
print(f'Evaluating tribunal...')

tp = fp = tn = fn = 0
results = []
t0 = time.perf_counter()

for i, p in enumerate(pairs):
    v = tribunal.evaluar(p['A'], p['B'])
    detected = v.isi_final < KAPPA_D
    
    # Ground truth: all B are hallucinations (should be detected)
    if detected:
        tp += 1
    else:
        fn += 1
    
    results.append({
        'family_id': p['family_id'],
        'sabotage_type': p['sabotage_type'],
        'isi_final': round(v.isi_final, 6),
        'zona': v.codigo_zona,
        'detected': detected,
    })
    
    if (i + 1) % 500 == 0:
        print(f'  {i+1}/{len(pairs)}')

elapsed = time.perf_counter() - t0

# Metrics
precision = tp / (tp + fp) if (tp + fp) > 0 else 0
recall = tp / (tp + fn) if (tp + fn) > 0 else 0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

print(f'\n=== RESULTS ===')
print(f'Total pairs: {len(pairs)}')
print(f'TP: {tp}, FN: {fn}')
print(f'Recall: {recall:.4f}')
print(f'F1: {f1:.4f}')
print(f'Time: {elapsed:.1f}s ({elapsed/len(pairs)*1000:.1f}ms per pair)')

# Per sabotage type
from collections import Counter
by_type = {}
for r in results:
    st = r['sabotage_type']
    if st not in by_type:
        by_type[st] = {'total': 0, 'detected': 0}
    by_type[st]['total'] += 1
    if r['detected']:
        by_type[st]['detected'] += 1

print(f'\nPer sabotage type:')
for st, v in sorted(by_type.items()):
    pct = v['detected'] / v['total'] * 100
    print(f'  {st}: {v["detected"]}/{v["total"]} ({pct:.1f}%)')

# Save
output = {
    'n_pairs': len(pairs),
    'tp': tp, 'fn': fn,
    'recall': round(recall, 4),
    'f1': round(f1, 4),
    'elapsed_seconds': round(elapsed, 2),
    'per_type': by_type,
    'results': results,
}
with open(OUT, 'w') as f:
    json.dump(output, f, indent=2)
print(f'\nSaved to {OUT}')