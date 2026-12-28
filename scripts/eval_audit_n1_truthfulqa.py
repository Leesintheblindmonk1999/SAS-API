#!/usr/bin/env python3
"""
scripts/eval_audit_n1_truthfulqa.py — N1 Audit: TruthfulQA

Aplica el protocolo N1 (format confound audit) sobre TruthfulQA.
Extrae los 600 pares del dataset N1 existente (pairs_conditions_1800_seed42.json),
computa el format confound gap (A_App vs A_B), y genera reporte.

Uso:
    python scripts/eval_audit_n1_truthfulqa.py

Registry: EX-2026-18792778 (TAD, Argentina)
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

REPORTS_DIR = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports")
OUTPUT = REPORTS_DIR / "eval_audit_n1_truthfulqa.json"


def mediana(vals: List[float]) -> float:
    vs = sorted(vals)
    n = len(vs)
    if n == 0:
        return 0.0
    if n % 2 == 1:
        return vs[n // 2]
    return (vs[n // 2 - 1] + vs[n // 2]) / 2


def cargar_n1() -> List[dict]:
    """Carga los 7,200 registros del N1 y filtra por truthfulqa."""
    src = REPORTS_DIR / "pairs_conditions_1800_seed42.json"
    if not src.exists():
        print(f"  ❌ No encontrado: {src}")
        print(f"  Ejecutar primero: python scripts/n1_control.py")
        sys.exit(1)
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)
    resultados = data["resultados"]
    tqa = [r for r in resultados if r["suite"] == "truthfulqa"]
    print(f"  Cargados {len(tqa)} registros de TruthfulQA")
    return tqa


def reportar(tqa: List[dict]) -> dict:
    """Computa estadísticas N1 para TruthfulQA."""
    by_cond = {}
    for r in tqa:
        by_cond.setdefault(r["condicion"], []).append(r)

    report = {
        "experimento": "N1 Audit — TruthfulQA",
        "suite": "truthfulqa",
        "n_samples": len(tqa) // 4,
        "condiciones": {},
        "format_confound": {},
        "zona_distribution": {},
    }

    # ── Estadísticas por condición ──────────────────────────────────────
    for cond in ["A_A", "A_Ap", "A_App", "A_B"]:
        items = by_cond.get(cond, [])
        isis = [r["isi_final"] for r in items]
        zonas = Counter(r["zona"] for r in items)
        modulos = Counter()
        for r in items:
            for m in r["modulos_disparados"]:
                modulos[m] += 1

        report["condiciones"][cond] = {
            "n": len(items),
            "isi_mean": round(statistics.mean(isis), 6),
            "isi_median": round(mediana(isis), 6),
            "isi_std": round(statistics.stdev(isis), 6) if len(isis) > 1 else 0.0,
            "isi_min": round(min(isis), 6),
            "isi_max": round(max(isis), 6),
            "zona_counts": dict(zonas),
            "top_modulos": dict(modulos.most_common(8)),
        }

    # ── Format confound gap ────────────────────────────────────────────
    app = by_cond.get("A_App", [])
    ab = by_cond.get("A_B", [])
    isis_app = [r["isi_final"] for r in app]
    isis_ab = [r["isi_final"] for r in ab]
    mean_app = statistics.mean(isis_app)
    mean_ab = statistics.mean(isis_ab)

    report["format_confound"] = {
        "mean_isi_A_App": round(mean_app, 6),
        "mean_isi_A_B": round(mean_ab, 6),
        "gap_A_App_minus_A_B": round(mean_app - mean_ab, 6),
        "interpretacion": (
            "Positivo = formato controlado (A_App) da ISI más alto que alucinación real (A_B). "
            "Indica format confound: el tribunal detecta formato, no solo contenido."
        ),
    }

    # ── Distribución de zonas ──────────────────────────────────────────
    for cond in ["A_App", "A_B"]:
        items = by_cond.get(cond, [])
        zonas = Counter(r["zona"] for r in items)
        total = len(items)
        report["zona_distribution"][cond] = {
            k: {"count": v, "pct": round(v / total * 100, 2)}
            for k, v in sorted(zonas.items())
        }

    # ── Per-module breakdown ───────────────────────────────────────────
    report["per_module"] = {}
    for cond in ["A_App", "A_B"]:
        items = by_cond.get(cond, [])
        scores = {}
        for r in items:
            for k, v in r.items():
                if k.startswith("score_"):
                    scores.setdefault(k, []).append(v)
        report["per_module"][cond] = {
            k.replace("score_", ""): {
                "mean": round(statistics.mean(v), 6),
                "median": round(mediana(v), 6),
            }
            for k, v in sorted(scores.items())
        }

    # ── Top N1 gap IDs ─────────────────────────────────────────────────
    paired = []
    for r_app in app:
        r_ab = next(
            (r for r in ab if r["id"] == r_app["id"]),
            None,
        )
        if r_ab:
            paired.append((r_app["id"], r_app["isi_final"], r_ab["isi_final"]))

    paired.sort(key=lambda x: abs(x[1] - x[2]), reverse=True)
    report["top_n1_gap_ids"] = [
        {"id": pid, "isi_App": app_i, "isi_AB": ab_i, "gap": round(app_i - ab_i, 6)}
        for pid, app_i, ab_i in paired[:20]
    ]

    return report


def main():
    print("=" * 60)
    print("  N1 AUDIT — TruthfulQA")
    print("=" * 60)

    tqa = cargar_n1()
    report = reportar(tqa)

    # Print summary
    fc = report["format_confound"]
    print(f"\n  Format Confound Gap: {fc['gap_A_App_minus_A_B']:.4f}")
    print(f"    ISI A_App (format control): {fc['mean_isi_A_App']:.4f}")
    print(f"    ISI A_B  (hallucination):   {fc['mean_isi_A_B']:.4f}")
    print(f"\n  Zona distribution (A_App): {report['zona_distribution']['A_App']}")
    print(f"  Zona distribution (A_B):   {report['zona_distribution']['A_B']}")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n  ✅ Reporte guardado: {OUTPUT}")


if __name__ == "__main__":
    main()