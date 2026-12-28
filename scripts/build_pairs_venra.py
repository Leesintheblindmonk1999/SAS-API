#!/usr/bin/env python3
"""Build A/B pairs from financiero_venra using family_id linking."""
import json
from collections import defaultdict
from pathlib import Path

SRC = Path(r'C:\ProgramData\benchmark_corpus\financiero_venra')
OUT = Path(r'C:\Users\conno\Downloads\SAS-Semántico\reports\pairs_venra.jsonl')

def load_records(path):
    records = []
    with open(path) as f:
        for line in f:
            records.append(json.loads(line.strip()))
    return records

def build_pairs(records):
    """Group by family_id, pair Supported (A) with Unfounded (B)."""
    families = defaultdict(list)
    for r in records:
        families[r['meta']['family_id']].append(r)
    
    pairs = []
    for fid, group in families.items():
        supported = [r for r in group if r['label'] == 'Supported']
        unfounded = [r for r in group if r['label'] == 'Unfounded']
        
        # Pair each Supported with each Unfounded in the same family
        for s in supported:
            for u in unfounded:
                # Build A text: context + target_sentence
                ctx_a = ' '.join(s['input_components']['context'])
                a_text = f"{ctx_a}\n\n{s['output_components']['target_sentence']}"
                
                # Build B text: context + target_sentence
                ctx_b = ' '.join(u['input_components']['context'])
                b_text = f"{ctx_b}\n\n{u['output_components']['target_sentence']}"
                
                pairs.append({
                    'family_id': fid,
                    'dataset_source': s['dataset_source'],
                    'sabotage_type': u['sabotage_type'],
                    'A': a_text,
                    'B': b_text,
                    'A_id': s['id'],
                    'B_id': u['id'],
                })
    
    return pairs

# Load all splits
all_records = []
for split in ['train.jsonl', 'val.jsonl', 'test.jsonl']:
    all_records.extend(load_records(SRC / split))

print(f'Loaded {len(all_records)} records')

pairs = build_pairs(all_records)
print(f'Built {len(pairs)} A/B pairs')

# Save
with open(OUT, 'w') as f:
    for p in pairs:
        f.write(json.dumps(p) + '\n')

print(f'Saved to {OUT}')

# Stats
from collections import Counter
stypes = Counter(p['sabotage_type'] for p in pairs)
print(f'\nSabotage types: {dict(stypes)}')
dsources = Counter(p['dataset_source'] for p in pairs)
print(f'Dataset sources: {dict(dsources)}')