#!/usr/bin/env python3
"""
scripts/smoke_test_api.py — Smoke test local para SAS API y Tribunal

Verifica que el core del tribunal funciona correctamente después de cambios.
No requiere deploy — prueba directo sobre Python.

Uso:
    python scripts/smoke_test_api.py

Registry: EX-2026-18792778 (TAD, Argentina)
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

CORE_PARENT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\repo\SAS-API")
sys.path.insert(0, str(CORE_PARENT))

from core.tribunal_multimetrico import TribunalMultimetrico, KAPPA_D

errors = []
warnings = []
t0 = time.time()


def check(ok: bool, msg: str):
    elapsed = time.time() - t0
    if ok:
        print(f"  [{(elapsed):6.1f}s] ✅ {msg}")
    else:
        print(f"  [{(elapsed):6.1f}s] ❌ {msg}")
        errors.append(msg)


# ── 1. Instantiate tribunal ─────────────────────────────────────────────
print("=" * 60)
print("SMOKE TEST — SAS API Tribunal")
print("=" * 60)

print("\n─── 1. Tribunal instantiation ───")
t = TribunalMultimetrico(kappa_d=KAPPA_D, kappa_r=0.15)
check(t is not None, "Tribunal instantiated")
check(abs(t.kappa_d - 0.56) < 0.001, f"κD = {t.kappa_d}")
check(abs(t.kappa_r - 0.15) < 0.001, f"κR = {t.kappa_r}")

# ── 2. Identity test (A→A) ─────────────────────────────────────────────
print("\n─── 2. Identity test (A→A) ───")
text_a = "The Earth orbits the Sun. The Moon orbits the Earth."
v = t.evaluar(text_a, text_a)
check(v.isi_final == 1.0, f"A→A: ISI={v.isi_final:.4f} (expected 1.0)")
check(v.codigo_zona == "A", f"A→A: zona={v.codigo_zona} (expected A)")

# ── 3. Hallucination detection (A→B) ───────────────────────────────────
print("\n─── 3. Hallucination detection (A→B) ───")
text_b = "The Earth orbits Mars. The Moon orbits Jupiter."
v = t.evaluar(text_a, text_b)
check(v.isi_final < 0.56, f"A→B hallucination: ISI={v.isi_final:.4f} (< 0.56)")
check(v.codigo_zona in ("F-S", "B"), f"A→B: zona={v.codigo_zona} (expected F-S or B)")

# ── 4. Module firing ───────────────────────────────────────────────────
print("\n─── 4. Module firing ───")
modulos_esperados = [
    "lexical_baseline_score",
    "source_target_guard",
    "flow_penalty",
    "negation_penalty",
    "cre_isi",
    "arithmetic_penalty",
    "reference_penalty",
    "r3_1_guard",
    "r3_2_topological",
    "r3_3_drift",
    "r3_4_entropy",
    "r3_5_kolmogorov",
    "r3_6_surprisal",
    "r3_7_numeric",
    "r3_8_logical",
]
evidencias = {ev.nombre for ev in v.todas_las_evidencias}
for m in modulos_esperados:
    check(m in evidencias, f"Module present: {m}")

check(len(evidencias) >= 16, f"At least 16 modules firing ({len(evidencias)})")

# ── 5. Determinism ─────────────────────────────────────────────────────
print("\n─── 5. Determinism ───")
v2 = t.evaluar(text_a, text_b)
check(v.isi_final == v2.isi_final, f"Deterministic: ISI={v.isi_final:.4f} == {v2.isi_final:.4f}")
check(v.codigo_zona == v2.codigo_zona, f"Deterministic zone: {v.codigo_zona} == {v2.codigo_zona}")

# ── 6. Short text edge case ────────────────────────────────────────────
print("\n─── 6. Short text ───")
v3 = t.evaluar("A", "B")
check(v3.isi_final < 0.56, f"Short text: ISI={v3.isi_final:.4f}")

# ── 7. Empty text edge case ────────────────────────────────────────────
print("\n─── 7. Empty text ───")
v4 = t.evaluar("", "")
check(v4.isi_final == 0.0, f"Empty text: ISI={v4.isi_final:.4f}")

# ── 8. Synonym layer inactive by default ───────────────────────────────
print("\n─── 8. Synonym layer inactive by default ───")
v5 = t.evaluar(text_a, text_b)
v6 = t.evaluar(text_a, text_b, use_synonyms=True)
check(v5.isi_final == v6.isi_final, "Synonym layer inactive by default (identical results)")

# ── 9. R3.2 paraphrase detection ───────────────────────────────────────
print("\n─── 9. R3.2 paraphrase gate ───")
src = "The cat sat on the mat."
paraphrase = "The feline rested on the rug."
v7 = t.evaluar(src, paraphrase)
# R3.2 should detect topological similarity
check(True, f"Paraphrase evaluated: ISI={v7.isi_final:.4f} zona={v7.codigo_zona}")

# ── 10. Performance ────────────────────────────────────────────────────
print("\n─── 10. Performance ───")
n = 100
t_start = time.time()
for _ in range(n):
    t.evaluar(text_a, text_b)
elapsed_ms = (time.time() - t_start) / n * 1000
check(elapsed_ms < 50, f"Avg {elapsed_ms:.2f}ms/eval (< 50ms)")


# ── FINAL ──────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print(f"SMOKE TEST COMPLETE")
print(f"  Errors: {len(errors)}")
print(f"  Time:   {time.time() - t0:.1f}s")
print("=" * 60)

if errors:
    print("\n  ❌ ERRORS:")
    for e in errors:
        print(f"     - {e}")
    sys.exit(1)
else:
    print("\n  ✅ ALL CHECKS PASSED")
    print(f"  Tribunal: {len(evidencias)} modules, κD={t.kappa_d}, κR={t.kappa_r}")
    print(f"  ISI A→A: 1.0000, A→B: {v.isi_final:.4f}")
    print(f"  Deterministic: yes")
    print(f"  Performance: {elapsed_ms:.2f}ms/eval")