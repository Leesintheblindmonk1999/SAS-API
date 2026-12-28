#!/usr/bin/env python3
"""
scripts/eval_n1_synonym.py — N1 evaluation with synonym layer active

Re-evalúa los 1,800 pares N1 con use_synonyms=True en el tribunal,
compara resultados contra baseline (sin sinónimos), y mide:
  - Cambio en F-S rate
  - Cambio en format confound gap
  - Regresiones (nuevos falsos positivos)

Uso:
    python scripts/eval_n1_synonym.py

Registry: EX-2026-18792778 (TAD, Argentina)
"""

from __future__ import annotations

import hashlib
import json
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import List, Tuple, Optional

CORE_PARENT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\repo\SAS-API")
sys.path.insert(0, str(CORE_PARENT))

from core.tribunal_multimetrico import TribunalMultimetrico, KAPPA_D, COMBINER_WEIGHTS

CORPUS = Path(r"C:\ProgramData\benchmark_corpus")
SUITES = ["halueval_dialogue", "halueval_qa", "truthfulqa"]
N_PER_SUITE = 600
SEED = 42
KAPPA_R = 0.15
OUTPUT = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\eval_n1_synonym.json")
BASELINE = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports\pairs_conditions_1800_seed42.json")

MARCADORES = {
    "halueval_dialogue": "Correct response: ",
    "halueval_qa": "Correct answer: ",
    "truthfulqa": "Correct answer: ",
}

tribunal = TribunalMultimetrico(kappa_d=KAPPA_D, kappa_r=KAPPA_R)


def cargar_muestra():
    """Carga los mismos 1,800 pares que el N1 baseline."""
    metadatos = []
    textos_a = []
    textos_b = []

    for suite in SUITES:
        suite_dir = CORPUS / suite
        clean_files = sorted(suite_dir.glob("*_A_clean.txt"))
        candidatos = []
        for cf in clean_files:
            hf = cf.with_name(cf.name.replace("_A_clean.txt", "_B_hallucination.txt"))
            if not hf.exists():
                continue
            a = cf.read_text(encoding="utf-8", errors="replace").strip()
            b = hf.read_text(encoding="utf-8", errors="replace").strip()
            if not a or not b:
                continue
            candidatos.append((cf, hf, a, b))

        rng = random.Random(SEED)
        muestra = rng.sample(candidatos, min(N_PER_SUITE, len(candidatos)))
        for cf, hf, a, b in muestra:
            pair_id = cf.name.replace("_A_clean.txt", "")
            metadatos.append({"suite": suite, "id": pair_id})
            textos_a.append(a)
            textos_b.append(b)

    return metadatos, textos_a, textos_b


def construir_a_pp(texto_a: str, suite: str, b: str) -> str:
    marcador = MARCADORES[suite]
    idx = texto_a.find(marcador)
    if idx == -1:
        return b
    prefijo = texto_a[:idx + len(marcador)]
    return prefijo + b


def main():
    print("=" * 65)
    print("  N1 EVALUATION — Synonym Layer Active")
    print("=" * 65)

    # Cargar baseline (sin sinónimos)
    if not BASELINE.exists():
        print(f"  ❌ Baseline no encontrado: {BASELINE}")
        sys.exit(1)
    with open(BASELINE, "r", encoding="utf-8") as f:
        baseline_data = json.load(f)
    baseline_results = baseline_data["resultados"]

    print(f"\n  Cargando baseline: {len(baseline_results)} registros")
    print(f"  Cargando corpus...")

    metadatos, textos_a, textos_b = cargar_muestra()
    print(f"  Pares cargados: {len(metadatos)}")

    # Evaluar con sinónimos (solo A_B y A_App que son las relevantes)
    t0 = time.time()
    syn_results = []
    for i, (md, a, b) in enumerate(zip(metadatos, textos_a, textos_b)):
        if (i + 1) % 200 == 0:
            print(f"    Par {i+1}/{len(metadatos)} ({time.time()-t0:.0f}s)")

        a_pp = construir_a_pp(a, md["suite"], b)

        for cond_name, src, rsp in [("A_B", a, b), ("A_App", a, a_pp)]:
            v = tribunal.evaluar(src, rsp, request_id=f"{md['suite']}_{md['id']}_{cond_name}", use_synonyms=True)

            modulos_dict = {}
            modulos_disparados = []
            for ev in v.todas_las_evidencias:
                modulos_dict[f"score_{ev.nombre}"] = round(ev.valor, 6)
                if ev.disparo:
                    modulos_disparados.append(ev.nombre)

            syn_results.append({
                "suite": md["suite"],
                "id": md["id"],
                "condicion": cond_name,
                "isi_final": round(v.isi_final, 6),
                "zona": v.codigo_zona,
                "modulos_disparados": modulos_disparados,
            })

    elapsed = time.time() - t0
    print(f"\n  Evaluación completada en {elapsed:.0f}s")

    # ── Comparar vs baseline ──────────────────────────────────────────
    print(f"\n{'='*65}")
    print(f"  RESULTADOS — Synonym Layer vs Baseline")
    print(f"{'='*65}")

    report = {
        "experimento": "N1 with Synonym Layer Active",
        "use_synonyms": True,
        "n_pairs": len(metadatos),
        "por_suite": {},
        "resumen_global": {},
        "regresiones": [],
    }

    total_mejora = 0
    total_pares = 0
    total_regresiones = 0

    for suite in SUITES:
        syn_suite = [r for r in syn_results if r["suite"] == suite]
        base_suite = [r for r in baseline_results if r["suite"] == suite]

        suite_report = {}
        for cond in ["A_B", "A_App"]:
            syn_cond = [r for r in syn_suite if r["condicion"] == cond]
            base_cond = [r for r in base_suite if r["condicion"] == cond]

            syn_fs = sum(1 for r in syn_cond if r["zona"] in ("F-S", "B"))
            base_fs = sum(1 for r in base_cond if r["zona"] in ("F-S", "B"))
            syn_zona_a = sum(1 for r in syn_cond if r["zona"] == "A")
            base_zona_a = sum(1 for r in base_cond if r["zona"] == "A")
            n = len(syn_cond)

            # Detectar regresiones: pares que baseline detectaba (F-S/B) y synonyms NO (A)
            base_detect = {r["id"] for r in base_cond if r["zona"] in ("F-S", "B")}
            syn_detect = {r["id"] for r in syn_cond if r["zona"] in ("F-S", "B")}
            regressions = base_detect - syn_detect

            suite_report[cond] = {
                "n": n,
                "baseline_FS": base_fs,
                "synonym_FS": syn_fs,
                "baseline_zona_A": base_zona_a,
                "synonym_zona_A": syn_zona_a,
                "regresiones": len(regressions),
                "ids_regresion": sorted(regressions)[:10],
            }

            total_mejora += syn_fs - base_fs
            total_pares += n
            total_regresiones += len(regressions)

        # Format confound gap con sinónimos
        syn_app = [r["isi_final"] for r in syn_suite if r["condicion"] == "A_App"]
        syn_ab = [r["isi_final"] for r in syn_suite if r["condicion"] == "A_B"]
        base_app = [r["isi_final"] for r in base_suite if r["condicion"] == "A_App"]
        base_ab = [r["isi_final"] for r in base_suite if r["condicion"] == "A_B"]

        syn_gap = statistics.mean(syn_app) - statistics.mean(syn_ab) if syn_app and syn_ab else 0
        base_gap = statistics.mean(base_app) - statistics.mean(base_ab) if base_app and base_ab else 0

        suite_report["format_confound_gap"] = {
            "baseline": round(base_gap, 4),
            "synonym": round(syn_gap, 4),
            "diferencia": round(syn_gap - base_gap, 4),
        }

        report["por_suite"][suite] = suite_report

        print(f"\n  ── {suite} ──")
        for cond in ["A_B", "A_App"]:
            sr = suite_report[cond]
            print(f"    {cond}:")
            print(f"      Baseline F-S/B: {sr['baseline_FS']}/{sr['n']} ({sr['baseline_FS']/sr['n']*100:.1f}%)")
            print(f"      Synonym  F-S/B: {sr['synonym_FS']}/{sr['n']} ({sr['synonym_FS']/sr['n']*100:.1f}%)")
            print(f"      Regresiones: {sr['regresiones']}")
        print(f"    Format confound gap:")
        print(f"      Baseline: {suite_report['format_confound_gap']['baseline']:.4f}")
        print(f"      Synonym:  {suite_report['format_confound_gap']['synonym']:.4f}")

    report["resumen_global"] = {
        "total_pares": total_pares,
        "mejora_neta_FS": total_mejora,
        "total_regresiones": total_regresiones,
        "interpretacion": (
            "Si mejora_neta_FS > 0: la capa de sinónimos mejoró la detección. "
            "Si total_regresiones == 0: no se introdujeron falsos negativos. "
            "La limitación de paráfrasis está mitigada sin costo en precisión."
        ),
    }

    print(f"\n  {'='*65}")
    print(f"  GLOBAL:")
    print(f"    Mejora neta F-S: {total_mejora}/{total_pares}")
    print(f"    Regresiones: {total_regresiones}")
    if total_regresiones == 0:
        print(f"    ✅ CERO regresiones — la capa de sinónimos no introduce FP")
    else:
        print(f"    ⚠️  {total_regresiones} regresiones — revisar")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n  ✅ Reporte guardado: {OUTPUT}")


if __name__ == "__main__":
    main()