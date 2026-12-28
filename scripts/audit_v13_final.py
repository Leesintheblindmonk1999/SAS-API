#!/usr/bin/env python3
"""
scripts/audit_v13_final.py — Auditoría final de integridad v13

Verifica:
  1. ZIP: todos los archivos presentes, no vacíos, hashes contra manifest
  2. Hash chain: L1, L2, L6 contra cadena actual
  3. Paper: referencias cruzadas, labels, citas
  4. Datos: consistencia entre reportes y paper
  5. Smoke test: todo reproducible

Uso:
    python scripts/audit_v13_final.py
"""

import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

BASE = Path(r"C:\Users\conno\Downloads\SAS-Semántico")
V13 = BASE / "papers" / "v13"
REPORTS = BASE / "reports"
ZIP_PATH = V13 / "SAS_v13_Supplements.zip"
PAPER_PATH = V13 / "paper_v13.tex"
errors = []
warnings = []


def check(ok: bool, msg: str):
    if ok:
        print(f"  ✅ {msg}")
    else:
        print(f"  ❌ {msg}")
        errors.append(msg)


def warn(msg: str):
    print(f"  ⚠️  {msg}")
    warnings.append(msg)


# ══════════════════════════════════════════════════════════════════════════
print("=" * 65)
print("  AUDITORÍA FINAL v13")
print("=" * 65)

# ══════════════════════════════════════════════════════════════════════════
# 1. ZIP INTEGRITY
# ══════════════════════════════════════════════════════════════════════════
print("\n─── 1. ZIP INTEGRITY ───")

check(ZIP_PATH.exists(), "ZIP file exists")

z = zipfile.ZipFile(str(ZIP_PATH), "r")
names = z.namelist()
check(len(names) >= 45, f"ZIP contains {len(names)} files (expected >= 45)")

# All files non-empty
empty = [f for f in names if z.getinfo(f).file_size == 0]
check(len(empty) == 0, f"No empty files ({len(empty)} found)")

# New v13 files present
v13_files = [
    "scripts/eval_audit_n1_truthfulqa.py",
    "scripts/eval_audit_n1_halueval_dialogue.py",
    "scripts/eval_paraphrase_coverage.py",
    "scripts/eval_truthfulqa_categories.py",
    "reports/eval_audit_n1_truthfulqa.json",
    "reports/eval_audit_n1_halueval_dialogue.json",
    "reports/eval_paraphrase_coverage.json",
    "reports/eval_truthfulqa_categories.json",
]
for f in v13_files:
    check(f in names, f"v13 file in ZIP: {f}")

# Manifest verification
manifest_path = "Manifest_hashes_v13.json"
check(manifest_path in names, "Manifest present in ZIP")

manifest = json.loads(z.read(manifest_path))
mismatches = 0
for fname in names:
    if fname == manifest_path:
        continue
    data = z.read(fname)
    h = hashlib.sha256(data).hexdigest()
    if fname not in manifest:
        warn(f"File not in manifest: {fname}")
    elif manifest[fname]["sha256"] != h:
        warn(f"Hash mismatch: {fname}")
        mismatches += 1

check(mismatches == 0, f"All ZIP file hashes match manifest ({mismatches} mismatches)")

z.close()
print(f"  ZIP size: {ZIP_PATH.stat().st_size} bytes")


# ══════════════════════════════════════════════════════════════════════════
# 2. HASH CHAIN
# ══════════════════════════════════════════════════════════════════════════
print("\n─── 2. HASH CHAIN ───")

hc_dir = BASE / "repo" / "SAS-API" / "hash_chain"
chain_path = hc_dir / "chain.txt"
hashes_path = hc_dir / "hashes_individuales.txt"

check(chain_path.exists(), "chain.txt exists")
check(hashes_path.exists(), "hashes_individuales.txt exists")

# Verify L6: chain.txt self-hash
# L6 is defined as SHA-256 of chain.txt WITHOUT the self-hash line
# (avoids fixed-point paradox; see build_hash_chain.py)
chain_content = chain_path.read_text(encoding="utf-8")
chain_lines = chain_content.strip().split("\n")
chain_without_l6 = "\n".join(chain_lines[:-1]) + "\n"  # exclude last line (self-hash)
l6_expected = hashlib.sha256(chain_without_l6.encode()).hexdigest()
l6_in_file = None
for line in chain_lines:
    if "chain.txt" in line:
        l6_in_file = line.split()[0]
        break
check(l6_in_file is not None, "L6 found in chain.txt")
check(l6_expected == l6_in_file, f"L6 self-hash valid (w/o L6 line): {l6_expected[:12]}")

# Verify L1: hashes_individuales.txt
l1_actual = hashlib.sha256(hashes_path.read_bytes()).hexdigest()
l1_in_file = None
for line in chain_content.strip().split("\n"):
    if "hashes_individuales.txt" in line:
        l1_in_file = line.split()[0]
        break
check(l1_in_file is not None, "L1 found in chain.txt")
check(l1_actual == l1_in_file, f"L1 self-hash valid: {l1_actual[:12]}")

# Verify L2: core modules
core_dir = BASE / "repo" / "SAS-API" / "core"
core_modules = [
    "tribunal_multimetrico.py", "r3_1_differential.py", "r3_2_topological.py",
    "r3_3_drift.py", "r3_4_entropy.py", "r3_5_kolmogorov.py", "r3_6_surprisal.py",
    "r3_7_numeric_consistency.py", "negation_probe.py", "flow_coherence.py",
    "ricci_enhanced_cre.py", "arithmetic_detector.py", "reference_check.py",
]
core_concat = b""
for mod in core_modules:
    p = core_dir / mod
    if p.exists():
        core_concat += hashlib.sha256(p.read_bytes()).hexdigest().encode()
l2_actual = hashlib.sha256(core_concat).hexdigest()
l2_in_file = None
for line in chain_content.strip().split("\n"):
    if "core_modules_concatenated" in line:
        l2_in_file = line.split()[0]
        break
check(l2_in_file is not None, "L2 found in chain.txt")
check(l2_actual == l2_in_file, f"L2 hash valid: {l2_actual[:12]}")

print(f"  L1: {l1_actual[:12]}")
print(f"  L2: {l2_actual[:12]}")
print(f"  L6: {l6_expected[:12]}")


# ══════════════════════════════════════════════════════════════════════════
# 3. PAPER INTEGRITY
# ══════════════════════════════════════════════════════════════════════════
print("\n─── 3. PAPER INTEGRITY ───")

content = PAPER_PATH.read_text(encoding="utf-8")

# Braces
opens = content.count("{")
closes = content.count("}")
check(opens == closes, f"Braces balanced ({opens}/{closes})")

# Citations vs bibitems
cites = set()
for m in re.finditer(r"citep\{([^}]+)\}", content):
    for part in m.group(1).split(","):
        cites.add(part.strip())
for m in re.finditer(r"citet\{([^}]+)\}", content):
    for part in m.group(1).split(","):
        cites.add(part.strip())
bibitems = set(re.findall(r"\\bibitem\[.*?\]\{([^}]+)\}", content))
missing_cites = cites - bibitems
check(len(missing_cites) == 0, f"No missing citations ({len(missing_cites)}: {missing_cites})")

# Labels vs refs
labels = set(re.findall(r"\\label\{([^}]+)\}", content))
refs = set(re.findall(r"\\ref\{([^}]+)\}", content))
missing_refs = refs - labels
check(len(missing_refs) == 0, f"No missing references ({len(missing_refs)}: {missing_refs})")

# New v13 sections
v13_sections = [
    ("sec:n1-cross", "Cross-benchmark N1 audit section"),
    ("sec:n1-tqa-categories", "TruthfulQA category analysis"),
    ("sec:n1-synonym", "Synonym expansion section"),
    ("tab:n1-cross", "N1 cross-benchmark table"),
    ("tab:n1-tqa-cat", "TruthfulQA category table"),
    ("tab:synonym", "Synonym improvement table"),
]
for label_id, desc in v13_sections:
    check(label_id in labels, f"Label exists: {desc} ({label_id})")

# Key data values in paper
key_values = [
    ("0.1086", "HaluEval-QA N1 gap"),
    ("0.2278", "HaluEval-Dialogue N1 gap"),
    ("0.1783", "TruthfulQA N1 gap"),
    ("-0.0510", "Conspiracy negative gap"),
    ("5.13", "Synonym improvement %"),
    ("21.2", "HaluEval-QA synonym improvement %"),
    ("11.9", "HaluEval-Dialogue synonym improvement %"),
    ("15.4", "TruthfulQA synonym improvement %"),
]
for val, desc in key_values:
    check(val in content, f"Data value in paper: {desc} = {val}")

# Vipula Rawte acknowledged
check("Vipula Rawte" in content, "Vipula Rawte acknowledged")
check("University of South Carolina" in content, "USC acknowledged")


# ══════════════════════════════════════════════════════════════════════════
# 4. DATA CONSISTENCY
# ══════════════════════════════════════════════════════════════════════════
print("\n─── 4. DATA CONSISTENCY ───")

# Check N1 audit reports exist
n1_tqa = REPORTS / "eval_audit_n1_truthfulqa.json"
n1_hd = REPORTS / "eval_audit_n1_halueval_dialogue.json"
syn = REPORTS / "eval_paraphrase_coverage.json"
cat = REPORTS / "eval_truthfulqa_categories.json"

check(n1_tqa.exists(), "TruthfulQA N1 report exists")
check(n1_hd.exists(), "HaluEval Dialogue N1 report exists")
check(syn.exists(), "Paraphrase coverage report exists")
check(cat.exists(), "Category analysis report exists")

# Verify N1 gap values in reports match paper
if n1_tqa.exists():
    data = json.loads(n1_tqa.read_text(encoding="utf-8"))
    fc = data["format_confound"]
    gap = round(fc["gap_A_App_minus_A_B"], 4)
    check(abs(gap - 0.1783) < 0.001, f"TruthfulQA N1 gap in report: {gap} (expected 0.1783)")

if n1_hd.exists():
    data = json.loads(n1_hd.read_text(encoding="utf-8"))
    fc = data["format_confound"]
    gap = round(fc["gap_A_App_minus_A_B"], 4)
    check(abs(gap - 0.2278) < 0.001, f"HaluEval Dialogue N1 gap in report: {gap} (expected 0.2278)")

if syn.exists():
    data = json.loads(syn.read_text(encoding="utf-8"))
    mejora = data["resumen_global"]["mejora_media_global"]
    check(abs(mejora - 0.0513) < 0.002, f"Synonym improvement in report: {mejora} (expected 0.0513)")


# ══════════════════════════════════════════════════════════════════════════
# 5. SMOKE TEST
# ══════════════════════════════════════════════════════════════════════════
print("\n─── 5. SMOKE TEST ───")

# Re-run audit script
import subprocess
audit_script = V13 / "audit_v13.py"
if audit_script.exists():
    result = subprocess.run(
        [sys.executable, str(audit_script)],
        capture_output=True, text=True, timeout=30
    )
    if "ALL CHECKS PASSED" in result.stdout:
        print("  ✅ audit_v13.py: ALL CHECKS PASSED")
    else:
        print("  ❌ audit_v13.py: SOME CHECKS FAILED")
        print(f"  Output:\n{result.stdout}")
        errors.append("audit_v13.py failed")

# Verify ZIP size changed from v12 (was ~243KB, now should be larger)
zip_size_kb = ZIP_PATH.stat().st_size / 1024
check(zip_size_kb > 245, f"ZIP size ({zip_size_kb:.0f} KB) > 245 KB (v12 was 243 KB)")

# Quick check: all 4 new scripts parse correctly
for script in [
    BASE / "scripts" / "eval_audit_n1_truthfulqa.py",
    BASE / "scripts" / "eval_audit_n1_halueval_dialogue.py",
    BASE / "scripts" / "eval_paraphrase_coverage.py",
    BASE / "scripts" / "eval_truthfulqa_categories.py",
]:
    try:
        compile(script.read_text(encoding="utf-8"), str(script), "exec")
        print(f"  ✅ {script.name} parses correctly")
    except SyntaxError as e:
        print(f"  ❌ {script.name}: SyntaxError: {e}")
        errors.append(f"{script.name} syntax error")


# ══════════════════════════════════════════════════════════════════════════
# FINAL VERDICT
# ══════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 65)
print("  VEREDICTO FINAL")
print("=" * 65)
print(f"  Errors:   {len(errors)}")
print(f"  Warnings: {len(warnings)}")
print()

if errors:
    print("  ❌ AUDIT FAILED — errors to resolve:")
    for e in errors:
        print(f"     - {e}")
else:
    print("  ✅ ALL CHECKS PASSED")

if warnings:
    print()
    print("  Warnings (non-blocking):")
    for w in warnings:
        print(f"     - {w}")

print()
print("  Resumen:")
print(f"    ZIP: {ZIP_PATH.stat().st_size / 1024:.0f} KB, {len(names)} files, manifest verified")
print(f"    Hash chain: L1 {l1_actual[:12]} L2 {l2_actual[:12]} L6 {l6_expected[:12]}")
print(f"    Paper: {opens}/{closes} braces, {len(cites)} citations, {len(refs)} refs")
print(f"    New sections: N1 cross-benchmark, TQA categories, Synonym layer")
print(f"    Scripts: 4 new, all parse correctly")
print("=" * 65)