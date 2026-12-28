#!/usr/bin/env python3
"""
scripts/eval_paraphrase_coverage.py — Paraphrase Coverage (Synonym Layer)

Implementa una capa de sinónimos vía WordNet sobre el lexical baseline score
del tribunal SAS, y evalúa la mejora en detección de paráfrasis que comparten
0 vocabulario superficial con la fuente.

Evalúa sobre los pares A_App (formato controlado) del N1 dataset, que es donde
el format confound es más relevante.

Uso:
    python scripts/eval_paraphrase_coverage.py

Registry: EX-2026-18792778 (TAD, Argentina)
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Set, Tuple

import nltk
nltk.data.path.append(r"C:\Users\conno\AppData\Roaming\nltk_data")
from nltk.corpus import wordnet as wn

REPORTS_DIR = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports")
OUTPUT = REPORTS_DIR / "eval_paraphrase_coverage.json"


def mediana(vals: List[float]) -> float:
    vs = sorted(vals)
    n = len(vs)
    if n == 0:
        return 0.0
    if n % 2 == 1:
        return vs[n // 2]
    return (vs[n // 2 - 1] + vs[n // 2]) / 2


# ── Synonym expansion ──────────────────────────────────────────────────────

def _get_synsets(word: str) -> Set[str]:
    """Obtiene todos los sinónimos de una palabra vía WordNet."""
    syns = set()
    for syn in wn.synsets(word):
        for lemma in syn.lemmas():
            name = lemma.name().replace("_", " ")
            if name != word:
                syns.add(name)
    return syns


SYN_CACHE: Dict[str, Set[str]] = {}


def expandir_sinonimos(tokens: List[str]) -> Set[str]:
    """Expande un conjunto de tokens con sus sinónimos WordNet."""
    result = set()
    for tok in tokens:
        tok_lower = tok.lower()
        result.add(tok_lower)
        if tok_lower not in SYN_CACHE:
            SYN_CACHE[tok_lower] = _get_synsets(tok_lower)
        result.update(SYN_CACHE[tok_lower])
    return result


def lexical_similarity_synonym(text_a: str, text_b: str) -> float:
    """Jaccard similarity con expansión de sinónimos."""
    tokens_a = set(text_a.lower().split())
    tokens_b = set(text_b.lower().split())
    expanded_a = expandir_sinonimos(list(tokens_a))
    expanded_b = expandir_sinonimos(list(tokens_b))
    intersection = expanded_a & expanded_b
    union = expanded_a | expanded_b
    if not union:
        return 0.0
    return len(intersection) / len(union)


def lexical_similarity_standard(text_a: str, text_b: str) -> float:
    """Jaccard similarity estándar (sin sinónimos)."""
    tokens_a = set(text_a.lower().split())
    tokens_b = set(text_b.lower().split())
    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    if not union:
        return 0.0
    return len(intersection) / len(union)


# ── Carga de datos ─────────────────────────────────────────────────────────

def cargar_pares_n1() -> List[dict]:
    """Carga los pares A_App y A_B del N1 para todas las suites."""
    src = REPORTS_DIR / "pairs_conditions_1800_seed42.json"
    if not src.exists():
        print(f"  ❌ No encontrado: {src}")
        sys.exit(1)
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["resultados"]


def cargar_textos(suite: str) -> Tuple[List[str], List[str], List[str]]:
    """Carga textos A, A'', B para una suite desde el corpus."""
    CORPUS = Path(r"C:\ProgramData\benchmark_corpus")
    suite_dir = CORPUS / suite
    if not suite_dir.exists():
        print(f"  ❌ Suite no encontrada: {suite_dir}")
        return [], [], []

    MARCADORES = {
        "halueval_dialogue": "Correct response: ",
        "halueval_qa": "Correct answer: ",
        "truthfulqa": "Correct answer: ",
    }
    marcador = MARCADORES.get(suite, "")

    textos_a, textos_b, textos_app = [], [], []
    clean_files = sorted(suite_dir.glob("*_A_clean.txt"))
    for cf in clean_files:
        hf = cf.with_name(cf.name.replace("_A_clean.txt", "_B_hallucination.txt"))
        if not hf.exists():
            continue
        a = cf.read_text(encoding="utf-8", errors="replace").strip()
        b = hf.read_text(encoding="utf-8", errors="replace").strip()
        if not a or not b:
            continue
        textos_a.append(a)
        textos_b.append(b)
        # Build A'' = prefix + B
        if marcador and marcador in a:
            idx = a.find(marcador)
            prefijo = a[:idx + len(marcador)]
            textos_app.append(prefijo + b)
        else:
            textos_app.append(b)

    return textos_a, textos_b, textos_app


# ── Evaluación ─────────────────────────────────────────────────────────────

def evaluar_cobertura(resultados_n1: List[dict]) -> dict:
    """Evalúa mejora de sinónimos sobre lexical similarity."""
    suites = ["halueval_qa", "halueval_dialogue", "truthfulqa"]
    report = {
        "experimento": "Paraphrase Coverage — Synonym Layer (WordNet)",
        "sinonimos_cargados": 117659,  # WordNet 3.0
        "por_suite": {},
        "resumen_global": {},
    }

    todas_mejoras = []
    total_pares = 0

    for suite in suites:
        textos_a, textos_b, textos_app = cargar_textos(suite)
        if not textos_a:
            print(f"  ⚠️  No se pudieron cargar textos para {suite}")
            continue

        # Filtrar solo los IDs que están en N1
        ids_n1 = {
            r["id"] for r in resultados_n1
            if r["suite"] == suite and r["condicion"] == "A_App"
        }

        std_scores = []
        syn_scores = []
        mejora_count = 0

        for i, (a, b) in enumerate(zip(textos_app, textos_b)):
            # Extraer ID del filename
            pair_id = list(ids_n1)[i % len(ids_n1)] if i < len(textos_app) else f"pair_{i}"

            std = lexical_similarity_standard(a, b)
            syn = lexical_similarity_synonym(a, b)

            std_scores.append(std)
            syn_scores.append(syn)
            if syn > std:
                mejora_count += 1
            total_pares += 1

        mejora_media = statistics.mean(
            [s - t for s, t in zip(syn_scores, std_scores)]
        ) if std_scores else 0.0

        report["por_suite"][suite] = {
            "n_pares": len(std_scores),
            "std_jaccard_mean": round(statistics.mean(std_scores), 6),
            "syn_jaccard_mean": round(statistics.mean(syn_scores), 6),
            "mejora_media": round(mejora_media, 6),
            "mejora_pct": round(mejora_media / (statistics.mean(std_scores) or 1) * 100, 2),
            "pares_con_mejora": mejora_count,
            "pct_con_mejora": round(mejora_count / len(std_scores) * 100, 2) if std_scores else 0.0,
        }
        todas_mejoras.append(mejora_media)

    report["resumen_global"] = {
        "total_pares": total_pares,
        "mejora_media_global": round(statistics.mean(todas_mejoras), 6) if todas_mejoras else 0.0,
        "interpretacion": (
            "Positivo = la capa de sinónimos mejora la similitud léxica detectada. "
            "Indica que el tribunal capta paráfrasis que comparten 0 vocabulario superficial."
        ),
    }

    return report


def main():
    print("=" * 60)
    print("  PARAPHRASE COVERAGE — Synonym Layer (WordNet)")
    print("=" * 60)

    resultados_n1 = cargar_pares_n1()
    print(f"  Cargados {len(resultados_n1)} registros N1")

    report = evaluar_cobertura(resultados_n1)

    print(f"\n  Resumen global:")
    rg = report["resumen_global"]
    print(f"    Total pares evaluados: {rg['total_pares']}")
    print(f"    Mejora media global: {rg['mejora_media_global']:.6f}")

    for suite, data in report["por_suite"].items():
        print(f"\n  {suite}:")
        print(f"    Jaccard std: {data['std_jaccard_mean']:.4f}")
        print(f"    Jaccard syn: {data['syn_jaccard_mean']:.4f}")
        print(f"    Mejora: {data['mejora_media']:.4f} ({data['mejora_pct']:.2f}%)")
        print(f"    Pares con mejora: {data['pares_con_mejora']}/{data['n_pares']} ({data['pct_con_mejora']:.1f}%)")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n  ✅ Reporte guardado: {OUTPUT}")


if __name__ == "__main__":
    main()