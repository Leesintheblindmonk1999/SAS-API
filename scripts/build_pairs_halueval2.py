#!/usr/bin/env python3
"""Build A/B pairs from HaluEval-2.0 annotations."""
import json
from pathlib import Path
from collections import Counter

BASE = Path("C:/ProgramData/benchmark_corpus/HaluEval-2.0-master")
OUT = Path("reports/pairs_halueval2.jsonl")

total_pairs = 0
by_domain = {}
by_label = Counter()

with open(OUT, "w", encoding="utf-8") as out:
    for f in sorted((BASE/"annotation/human_annotation").glob("*.json")):
        data = json.load(open(f, encoding="utf-8"))
        domain = f.stem
        domain_stats = {"total": 0, "hallucinated": 0, "factual": 0}
        
        for rec in data:
            # A: join chatgpt_fact list into single text
            facts = rec["chatgpt_fact"]
            if isinstance(facts, list):
                source_a = "\n".join(facts)
            else:
                source_a = str(facts)
            
            # B: the generated response
            response_b = rec["chatgpt_response"]
            
            # Label: hallucinated if ANY fact is false
            judge = rec["human_judge"]
            if isinstance(judge, list):
                has_false = any(j == "false" or j is False or j == "False" for j in judge)
                is_hallucinated = has_false
            else:
                is_hallucinated = (judge == "hallucinated" or judge is False)
            
            pair = {
                "id": rec["id"],
                "domain": domain,
                "query": rec["user_query"],
                "A": source_a,
                "B": response_b,
                "is_hallucinated": is_hallucinated,
                "human_judge": judge,
                "n_facts": len(facts) if isinstance(facts, list) else 1,
            }
            out.write(json.dumps(pair, ensure_ascii=False) + "\n")
            
            total_pairs += 1
            domain_stats["total"] += 1
            by_label["hallucinated" if is_hallucinated else "factual"] += 1
            if is_hallucinated:
                domain_stats["hallucinated"] += 1
            else:
                domain_stats["factual"] += 1
        
        by_domain[domain] = domain_stats

print(f"Total pairs built: {total_pairs}")
print(f"Label distribution: {dict(by_label)}")
print()
print("Per domain:")
for d, s in sorted(by_domain.items()):
    pct_h = s["hallucinated"] / s["total"] * 100 if s["total"] else 0
    print(f"  {d}: {s['total']} pairs, {s['hallucinated']} hallucinated ({pct_h:.1f}%), {s['factual']} factual")

# Check A/B length stats
pairs = [json.loads(l) for l in open(OUT, encoding="utf-8")]
a_lens = [len(p["A"]) for p in pairs]
b_lens = [len(p["B"]) for p in pairs]
print()
print(f"A length: min={min(a_lens)}, mean={sum(a_lens)/len(a_lens):.0f}, max={max(a_lens)}")
print(f"B length: min={min(b_lens)}, mean={sum(b_lens)/len(b_lens):.0f}, max={max(b_lens)}")
print(f"Saved to {OUT}")