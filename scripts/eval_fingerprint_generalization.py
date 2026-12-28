#!/usr/bin/env python3
"""
scripts/eval_fingerprint_generalization.py — Fingerprint generalization test

Tests whether the structural fingerprint separation (A→A'' vs A→B) observed
on MedHallu (κP = 0.4039) generalizes to HaluEval and TruthfulQA.

Uses the N1 1,800 pairs (which have all 4 conditions) to compute
fingerprint distances on non-MedHallu data.

Usage:
    python scripts/eval_fingerprint_generalization.py
"""

from __future__ import annotations
import json, math, random, re, statistics, sys
from collections import Counter
from pathlib import Path
from typing import List, Tuple

CORPUS = Path(r"C:\ProgramData\benchmark_corpus")
SUITES = ["halueval_dialogue", "halueval_qa", "truthfulqa"]
N_PER_SUITE = 600
SEED = 42

MARCADORES = {
    "halueval_dialogue": "Correct response: ",
    "halueval_qa": "Correct answer: ",
    "truthfulqa": "Correct answer: ",
}

FUNCTION_WORDS = set(
    "the a an in on at of to for with by from as is are was were be been being "
    "and or but not no so if then than that this these those it its he she they "
    "we you i me my your our their him her them".split()
)

def tokens(t): return re.findall(r"\b\w+\b", t.lower())
def sentences(t): return [s.strip() for s in re.split(r"[.!?]+", t) if s.strip()]
def shannon_entropy(t):
    if not t: return 0.0
    c = Counter(t); n = len(t)
    return -sum((v/n)*math.log2(v/n) for v in c.values())

def relational_features(src, rsp):
    s_sent = sentences(src); r_sent = sentences(rsp)
    s_lens = [len(tokens(s)) for s in s_sent]
    r_lens = [len(tokens(s)) for s in r_sent]
    n = min(len(s_lens), len(r_lens))
    corr = 0.0
    if n >= 2:
        try: corr = statistics.correlation(s_lens[:n], r_lens[:n])
        except statistics.StatisticsError: corr = 0.0
    def fw_ratio(t):
        toks = tokens(t)
        return sum(1 for w in toks if w in FUNCTION_WORDS) / max(len(toks), 1)
    fw_diff = abs(fw_ratio(src) - fw_ratio(rsp))
    s_bigrams = set(zip(tokens(src), tokens(src)[1:]))
    r_toks = tokens(rsp)
    r_bigrams = set(zip(r_toks, r_toks[1:]))
    preserved = len(s_bigrams & r_bigrams) / max(len(s_bigrams), 1)
    return {"sentence_len_corr": round(corr, 4), "fw_ratio_diff": round(fw_diff, 4),
            "bigram_preservation": round(preserved, 4)}

def absolute_features(t):
    sents = sentences(t); words = tokens(t)
    proper = [w for w in re.findall(r"\b[A-Z][a-z]+\b", t)
              if w.lower() not in ("the","a","an","in","on","at")]
    numerals = re.findall(r"\d+", t)
    negations = re.findall(r"\b(not|never|no|without|despite)\b", t.lower())
    causal = re.findall(r"\b(because|therefore|thus|hence|so|since)\b", t.lower())
    return {"n_sentences": len(sents), "avg_sentence_len": len(words)/max(len(sents),1),
            "n_proper_nouns": len(proper), "n_numerals": len(numerals),
            "n_negations": len(negations), "n_causal": len(causal),
            "char_entropy": round(shannon_entropy(t), 4)}

def fp_dist(f1, f2):
    keys = set(f1) & set(f2)
    if not keys: return 1.0
    dists = []
    for k in keys:
        denom = max(abs(f1[k]), abs(f2[k]), 1e-6)
        dists.append(abs(f1[k] - f2[k]) / denom)
    return sum(dists) / len(dists)

def construir_a_pp(texto_a: str, suite: str, b: str) -> str:
    marcador = MARCADORES[suite]
    idx = texto_a.find(marcador)
    if idx == -1:
        return None
    prefijo = texto_a[:idx + len(marcador)]
    return prefijo + b

def load_sample() -> List[dict]:
    """Load 1,800 pairs with A, A', B, A''."""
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
            a_pp = construir_a_pp(a, suite, b)
            if a_pp is None:
                continue
            records.append({
                "suite": suite,
                "id": pair_id,
                "A": a,
                "B": b,
                "A_pp": a_pp,
            })
    return records

def compute_fingerprints(records: List[dict]) -> dict:
    """Compute fingerprint distances for A→A'' and A→B."""
    dist_app, dist_b = [], []
    
    for rec in records:
        a = rec["A"]; app = rec["A_pp"]; b = rec["B"]
        
        # Source features (A vs A for relational identity)
        f_src = {**absolute_features(a), **relational_features(a, a)}
        
        # A→A'' (format-controlled)
        f_app = {**absolute_features(app), **relational_features(a, app)}
        dist_app.append(fp_dist(f_src, f_app))
        
        # A→B (hallucination)
        f_b = {**absolute_features(b), **relational_features(a, b)}
        dist_b.append(fp_dist(f_src, f_b))
    
    return {"A_pp": dist_app, "B": dist_b}

def pctiles(vals):
    s = sorted(vals)
    def p(pct): return round(s[min(len(s)-1, int(len(s)*pct))], 4)
    return {"mean": round(statistics.mean(vals), 4), "median": p(0.50),
            "p5": p(0.05), "p10": p(0.10), "p25": p(0.25),
            "p75": p(0.75), "p90": p(0.90), "p95": p(0.95)}

def main():
    print("=" * 60)
    print("FINGERPRINT GENERALIZATION TEST")
    print("=" * 60)
    
    print("\nLoading 1,800 pairs (HaluEval + TruthfulQA)...")
    records = load_sample()
    print(f"  Loaded {len(records)} records")
    
    print("\nComputing fingerprint distances...")
    dists = compute_fingerprints(records)
    
    print("\n  ── A→A'' (format-controlled) ──")
    s_app = pctiles(dists["A_pp"])
    print(f"    mean={s_app['mean']} p5={s_app['p5']} p10={s_app['p10']} "
          f"p25={s_app['p25']} p50={s_app['median']} p75={s_app['p75']} "
          f"p90={s_app['p90']} p95={s_app['p95']}")
    
    print("\n  ── A→B (hallucination) ──")
    s_b = pctiles(dists["B"])
    print(f"    mean={s_b['mean']} p5={s_b['p5']} p10={s_b['p10']} "
          f"p25={s_b['p25']} p50={s_b['median']} p75={s_b['p75']} "
          f"p90={s_b['p90']} p95={s_b['p95']}")
    
    # Check separation
    p95_app = s_app["p95"]
    p5_b = s_b["p5"]
    kp = 0.4039
    
    print(f"\n  ── κP Validation ──")
    print(f"    A→A'' p95 = {p95_app}")
    print(f"    A→B   p5  = {p5_b}")
    print(f"    κP (MedHallu) = {kp}")
    
    if p95_app < p5_b:
        print(f"    ✅ SEPARATION HOLDS: p95_app ({p95_app}) < p5_b ({p5_b})")
        print(f"    → κP = {kp} is valid on HaluEval/TruthfulQA")
    else:
        print(f"    ❌ SEPARATION FAILS: p95_app ({p95_app}) >= p5_b ({p5_b})")
        print(f"    → κP = {kp} may not generalize")
    
    # Compare with MedHallu reference
    print(f"\n  ── Comparison with MedHallu ──")
    print(f"    MedHallu:  A→A'' p95 = 0.2499, A→B p5 = 0.5579, gap = 0.3080")
    print(f"    HaluEval:  A→A'' p95 = {p95_app}, A→B p5 = {p5_b}, gap = {round(p5_b - p95_app, 4)}")
    
    # Per-suite breakdown
    print(f"\n  ── Per-Suite Breakdown ──")
    for suite in SUITES:
        suite_recs = [r for r in records if r["suite"] == suite]
        suite_dists = compute_fingerprints(suite_recs)
        s_app_s = pctiles(suite_dists["A_pp"])
        s_b_s = pctiles(suite_dists["B"])
        gap = round(s_b_s["p5"] - s_app_s["p95"], 4)
        status = "✅" if s_app_s["p95"] < s_b_s["p5"] else "❌"
        print(f"    {suite}: A→A'' p95={s_app_s['p95']}, A→B p5={s_b_s['p5']}, gap={gap} {status}")
    
    # Save results
    output = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\eval_fingerprint_generalization.json")
    with open(output, "w", encoding="utf-8") as f:
        json.dump({
            "n_records": len(records),
            "kappa_P_medhallu": kp,
            "A_pp": s_app,
            "B": s_b,
            "separation_holds": p95_app < p5_b,
        }, f, indent=2, ensure_ascii=False)
    print(f"\n  Results saved to {output}")

if __name__ == "__main__":
    main()