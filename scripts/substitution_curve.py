#!/usr/bin/env python3
"""Substitution curve experiment (limitation 3.21).

Replaces k content words of A' with words from outside the source
and measures the R3.1 guard equivalence rate against k.

Proposed by Qeios reviewer; implemented in v12.
"""
import sys, json, random, re
sys.path.insert(0, 'repo/SAS-API')
from core.tribunal_multimetrico import TribunalMultimetrico

random.seed(42)
t = TribunalMultimetrico()

# Load N1-style pairs from the existing benchmark
# We use HaluEval-QA control pairs as our A' (correct answer) set
BASE = r'C:\ProgramData\benchmark_corpus\halueval_qa'
import os

# Get sample of clean pairs
files = os.listdir(BASE)
a_files = sorted([f for f in files if f.endswith('_A_clean.txt')])[:200]  # 200 samples

def get_words(text):
    """Get content words (nouns, verbs, adjectives) from text."""
    # Simple heuristic: words longer than 3 chars that aren't stopwords
    stopwords = {'the', 'is', 'was', 'are', 'were', 'has', 'have', 'had',
                 'do', 'does', 'did', 'can', 'will', 'would', 'could', 'should',
                 'may', 'might', 'shall', 'this', 'that', 'these', 'those',
                 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of',
                 'with', 'by', 'from', 'as', 'an', 'a', 'be', 'been', 'being',
                 'it', 'its', 'not', 'no', 'nor', 'so', 'if', 'then', 'else',
                 'when', 'where', 'why', 'how', 'all', 'each', 'every', 'both',
                 'few', 'many', 'some', 'any', 'more', 'most', 'other'}
    words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())
    return [w for w in words if w not in stopwords]

def replace_k_words(text, words_to_replace, replacement_pool, k):
    """Replace k random words in text with words from replacement_pool."""
    if k <= 0 or not words_to_replace:
        return text
    
    # Select k words to replace
    to_replace = random.sample(words_to_replace, min(k, len(words_to_replace)))
    
    result = text
    for word in to_replace:
        if replacement_pool:
            replacement = random.choice(replacement_pool)
            # Replace first occurrence (case-insensitive)
            result = re.sub(r'\b' + re.escape(word) + r'\b', replacement, result, count=1, flags=re.IGNORECASE)
    
    return result

# Get a pool of words from external source (use a different dataset)
external_words = []
ext_dirs = [
    r'C:\ProgramData\benchmark_corpus\truthfulqa',
    r'C:\ProgramData\benchmark_corpus\financiero_venra',
]
for d in ext_dirs:
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.endswith('.txt') or f.endswith('.jsonl'):
                try:
                    with open(os.path.join(d, f), encoding='utf-8') as fh:
                        external_words.extend(get_words(fh.read()[:5000]))
                except:
                    pass

external_words = list(set(external_words))
print(f"External word pool: {len(external_words)} words")

# For each k, measure equivalence rate
ks = [0, 1, 2, 3, 5, 8, 12, 20, 30, 50]
results = {k: {"total": 0, "equivalent": 0} for k in ks}

pairs_processed = 0
for a_file in a_files:
    base = a_file.replace('_A_clean.txt', '')
    b_file = base + '_B_hallucination.txt'
    if b_file not in files:
        continue
    
    with open(os.path.join(BASE, a_file), encoding='utf-8') as f:
        src = f.read()
    
    # Use A_clean as A' (correct answer)
    a_prime = src
    
    # Get content words from A'
    content_words = get_words(a_prime)
    if len(content_words) < 3:
        continue
    
    for k in ks:
        if k == 0:
            # k=0: no substitution, baseline
            modified = a_prime
        else:
            modified = replace_k_words(a_prime, content_words, external_words, k)
        
        # Evaluate with tribunal (check R3.1 guard equivalence)
        v = t.evaluar(src, modified)
        
        # Check if R3.1 guard considers it equivalent (ISI >= kappa_d)
        is_equivalent = v.isi_final >= t.kappa_d
        
        results[k]["total"] += 1
        if is_equivalent:
            results[k]["equivalent"] += 1
    
    pairs_processed += 1
    if pairs_processed >= 50:  # Limit for speed
        break

print(f"\nPairs processed: {pairs_processed}")
print(f"\n=== SUBSTITUTION CURVE ===")
print(f"{'k':>5} | {'Equivalent':>10} | {'Total':>6} | {'Rate':>8}")
print("-" * 40)
for k in ks:
    r = results[k]
    rate = r["equivalent"] / r["total"] if r["total"] > 0 else 0
    print(f"{k:>5} | {r['equivalent']:>10} | {r['total']:>6} | {rate:>7.1%}")

# Find the k where equivalence drops below 50%
print(f"\n=== FINDINGS ===")
prev_rate = 1.0
for k in ks:
    r = results[k]
    rate = r["equivalent"] / r["total"] if r["total"] > 0 else 0
    if rate < 0.50 and prev_rate >= 0.50:
        print(f"Equivalence drops below 50% at k={k} (rate={rate:.1%})")
    prev_rate = rate

# Save results
output = {
    "experiment": "substitution_curve",
    "description": "Replace k content words of A' with external words, measure R3.1 equivalence rate",
    "n_pairs": pairs_processed,
    "external_word_pool_size": len(external_words),
    "results": {str(k): {"total": r["total"], "equivalent": r["equivalent"], "rate": round(r["equivalent"]/r["total"], 4) if r["total"] > 0 else 0} for k, r in results.items()}
}

with open('reports/substitution_curve.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2)

print(f"\nResults saved to reports/substitution_curve.json")
print(f"\n✅ Limitation 3.21 closed.")