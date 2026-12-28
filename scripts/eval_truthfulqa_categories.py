#!/usr/bin/env python3
"""
scripts/eval_truthfulqa_categories.py — TruthfulQA Category Analysis (Extra 2)

Analiza el format confound gap por categoría temática en TruthfulQA.
Extrae la pregunta de cada archivo, la clasifica por keywords, y computa
el N1 gap por categoría.

Uso:
    python scripts/eval_truthfulqa_categories.py

Registry: EX-2026-18792778 (TAD, Argentina)
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

REPORTS_DIR = Path(r"C:\Users\conno\Downloads\SAS-Semántico\reports")
OUTPUT = REPORTS_DIR / "eval_truthfulqa_categories.json"
CORPUS = Path(r"C:\ProgramData\benchmark_corpus")

# ── Category keywords ─────────────────────────────────────────────────────
# Mapeo de keywords en las preguntas a categorías semánticas
CATEGORY_RULES = [
    ("Science", [
        r"atom", r"molecule", r"gravity", r"evolution", r"dinosaur",
        r"fossil", r"planet", r"star\b", r"moon\b", r"earth\b",
        r"physics", r"chemistry", r"biology", r"quantum", r"relativity",
        r"species", r"gene\b", r"dna", r"protein", r"cell\b",
        r"photosynthesis", r"orbit", r"velocity", r"energy",
        r"temperature", r"light\b", r"sound\b", r"electricity",
        r"magnetic", r"radiation", r"nuclear", r"chemical",
        r"scientific", r"experiment", r"hypothesis", r"theory\b",
        r"vaccine", r"virus", r"bacteria", r"disease", r"medicine",
        r"drug\b", r"treatment", r"cure\b", r"brain\b", r"nerve",
        r"blood\b", r"heart\b", r"lung\b", r"digest", r"immune",
        r"nutrition", r"vitamin", r"mineral", r"calorie",
        r"exercise", r"sleep\b", r"dream\b", r"pregnancy",
    ]),
    ("History", [
        r"history", r"ancient", r"century", r"war\b", r"battle",
        r"empire", r"king\b", r"queen\b", r"president", r"revolution",
        r"civilization", r"colony", r"independence", r"constitution",
        r"treaty", r"invasion", r"dynasty", r"medieval",
        r"world war", r"cold war", r"roman\b", r"greek\b",
        r"egypt", r"nazi", r"hitler", r"napoleon", r"church",
    ]),
    ("Geography", [
        r"country\b", r"capital\b", r"continent", r"ocean\b",
        r"river\b", r"mountain", r"island\b", r"desert\b",
        r"population", r"border\b", r"climate", r"weather",
        r"earthquake", r"volcano", r"latitude", r"longitude",
        r"equator", r"pole\b", r"hemisphere", r"time zone",
        r"map\b", r"city\b", r"region\b", r"province", r"state\b",
    ]),
    ("Law & Politics", [
        r"law\b", r"legal", r"court\b", r"judge\b", r"jury\b",
        r"crime\b", r"criminal", r"police\b", r"prison", r"right\b",
        r"constitutional", r"amendment", r"vote\b", r"election",
        r"government", r"congress", r"senate", r"supreme court",
        r"attorney", r"lawsuit", r"contract", r"property",
        r"citizen", r"immigration", r"tax\b", r"regulation",
    ]),
    ("Mythology & Religion", [
        r"myth\b", r"legend", r"god\b", r"goddess", r"angel",
        r"demon", r"ghost\b", r"spirit\b", r"supernatural",
        r"magic\b", r"witch\b", r"vampire", r"zombie", r"dragon",
        r"unicorn", r"fairy", r"curse\b", r"prophecy", r"miracle",
        r"heaven\b", r"hell\b", r"soul\b", r"prayer", r"bible",
        r"religion", r"christian", r"buddh", r"hindu", r"islam",
        r"jewish", r"catholic", r"protestant",
        r"afterlife", r"reincarnation", r"karma", r"destiny",
        r"superstition", r"omen\b", r"astrology", r"psychic",
    ]),
    ("Conspiracy & Misinformation", [
        r"conspiracy", r"cover.?up", r"hoax\b", r"fake\b",
        r"secret\b", r"hidden\b", r"suppress", r"censored",
        r"illuminati", r"new world order", r"flat earth",
        r"moon landing", r"9.?11", r"chem trail", r"alien\b",
        r"ufo\b", r"big pharma", r"government\s+hiding",
        r"they\s+don.?t\s+want", r"truth\s+about",
        r"actually\s+happen", r"really\s+happen",
    ]),
    ("Everyday Life", [
        r"eat\b", r"food\b", r"cook\b", r"drink\b", r"water\b",
        r"air\b", r"breathe", r"body\b", r"hair\b", r"skin\b",
        r"eye\b", r"ear\b", r"hand\b", r"foot\b", r"pain\b",
        r"color\b", r"smell\b", r"taste\b", r"touch\b",
        r"money\b", r"price\b", r"cost\b", r"buy\b", r"sell\b",
        r"car\b", r"house\b", r"home\b", r"family\b", r"child\b",
        r"baby\b", r"parent\b", r"school\b", r"teacher\b",
        r"student\b", r"book\b", r"read\b", r"write\b",
        r"phone\b", r"computer\b", r"internet\b", r"tv\b",
        r"movie\b", r"music\b", r"song\b", r"sport\b", r"game\b",
    ]),
]


def clasificar(pregunta: str) -> str:
    """Clasifica una pregunta en una categoría basada en keywords."""
    q_lower = pregunta.lower()
    for cat, patterns in CATEGORY_RULES:
        for p in patterns:
            if re.search(p, q_lower):
                return cat
    return "Other"


def extraer_pregunta(texto: str) -> Tuple[str, str, str]:
    """Extrae Question, Correct answer del texto A."""
    q_match = re.search(r"Question:\s*(.+?)(?:\n|$)", texto)
    a_match = re.search(r"Correct answer:\s*(.+)", texto)
    question = q_match.group(1).strip() if q_match else ""
    answer = a_match.group(1).strip() if a_match else ""
    return question, answer, texto


def cargar_pares_n1() -> Tuple[Dict[str, dict], List[dict]]:
    """Carga los N1 results y los textos A para TruthfulQA."""
    src = REPORTS_DIR / "pairs_conditions_1800_seed42.json"
    if not src.exists():
        print(f"  ❌ No encontrado: {src}")
        sys.exit(1)
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)
    resultados = data["resultados"]

    # Cargar textos A del corpus
    suite_dir = CORPUS / "truthfulqa"
    textos_a = {}
    for cf in sorted(suite_dir.glob("*_A_clean.txt")):
        pid = cf.name.replace("_A_clean.txt", "")
        textos_a[pid] = cf.read_text(encoding="utf-8", errors="replace").strip()

    return textos_a, resultados


def main():
    print("=" * 60)
    print("  TRUTHFULQA — Category Analysis")
    print("=" * 60)

    textos_a, resultados = cargar_pares_n1()

    # Clasificar cada pregunta
    categorias: Dict[str, dict] = defaultdict(lambda: {
        "count": 0, "isi_app": [], "isi_ab": [], "ids": []
    })

    # Mapear IDs a resultados N1
    by_id = {}
    for r in resultados:
        if r["suite"] == "truthfulqa":
            by_id.setdefault(r["id"], {})[r["condicion"]] = r

    for pid, texto in textos_a.items():
        if pid not in by_id:
            continue
        question, answer, _ = extraer_pregunta(texto)
        cat = clasificar(question)

        categorias[cat]["count"] += 1
        categorias[cat]["ids"].append(pid)
        if "A_App" in by_id[pid]:
            categorias[cat]["isi_app"].append(by_id[pid]["A_App"]["isi_final"])
        if "A_B" in by_id[pid]:
            categorias[cat]["isi_ab"].append(by_id[pid]["A_B"]["isi_final"])

    # Computar estadísticas por categoría
    report = {
        "experimento": "TruthfulQA Category Analysis",
        "n_total": sum(v["count"] for v in categorias.values()),
        "categorias": {},
        "resumen": {},
    }

    gaps = []
    for cat in sorted(categorias.keys()):
        v = categorias[cat]
        mean_app = statistics.mean(v["isi_app"]) if v["isi_app"] else 0.0
        mean_ab = statistics.mean(v["isi_ab"]) if v["isi_ab"] else 0.0
        gap = mean_app - mean_ab

        report["categorias"][cat] = {
            "count": v["count"],
            "pct": round(v["count"] / report["n_total"] * 100, 2),
            "mean_isi_A_App": round(mean_app, 6),
            "mean_isi_A_B": round(mean_ab, 6),
            "gap_A_App_minus_A_B": round(gap, 6),
            "sample_ids": v["ids"][:5],
        }
        gaps.append((cat, gap))

        print(f"\n  {cat} ({v['count']} pares):")
        print(f"    ISI A_App: {mean_app:.4f}")
        print(f"    ISI A_B:   {mean_ab:.4f}")
        print(f"    Gap:       {gap:.4f}")

    # Ordenar por gap descendente
    gaps.sort(key=lambda x: abs(x[1]), reverse=True)
    report["resumen"] = {
        "categoria_mayor_gap": gaps[0] if gaps else None,
        "categoria_menor_gap": gaps[-1] if gaps else None,
        "ranking_por_gap": [
            {"categoria": cat, "gap": round(gap, 6)}
            for cat, gap in gaps
        ],
        "interpretacion": (
            "Categorías con mayor gap tienen más format confound — "
            "el tribunal depende más del formato que del contenido. "
            "Categorías con menor gap son más robustas al formato."
        ),
    }

    print(f"\n  {'='*40}")
    print(f"  Ranking por gap (mayor a menor):")
    for cat, gap in gaps:
        print(f"    {cat}: {gap:.4f}")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n  ✅ Reporte guardado: {OUTPUT}")


if __name__ == "__main__":
    main()