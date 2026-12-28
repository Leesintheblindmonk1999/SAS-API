"""
r3_9_synonym.py — R3.9 Synonym Rescue Module
═══════════════════════════════════════════════════════════════════════════════
Post-veredict rescue module. Aplica un bonus acotado al ISI cuando detecta
sinónimos entre source (A) y response (B) que el lexical baseline no capturó.

A diferencia de la capa de sinónimos dentro de lexical_baseline (que afecta
la cascada multiplicativa y genera regresiones), R3.9 actúa DESPUÉS del
veredicto: solo rescata pares que ya están en zona B (borderline) cuando
hay evidencia de sinonimia no detectada.

Protecciones:
  1. Solo nouns, verbs, adjectives (WordNet POS filter)
  2. Solo tokens > 3 chars (excluye function words)
  3. Solo primer synset (sentido más común)
  4. Bonus máximo +0.05 (no puede cruzar κD solo)
  5. Solo se activa si ISI está en zona B (0.15-0.56)

100% Python standard library + NLTK WordNet (lazy-loaded).
Zero external API calls. ~100 us/pair.

Registry: TAD EX-2026-18792778
Author: Gonzalo Emir Durante — Project Manifold 0.56
License: Durante Invariance License v1.0
"""

from __future__ import annotations

import re
from typing import Optional

# ── Constants ──────────────────────────────────────────────────────────────────
R3_9_SYNONYM_BONUS: float = 0.05
R3_9_MIN_ISI: float = 0.15  # Solo rescata pares en zona B
R3_9_MAX_ISI: float = 0.56  # No rescata si ya está en zona A


def _get_synonym(tok: str):
    """Retorna el primer sinónimo del primer synset WordNet, o None.
    Solo nouns, verbs, adjectives."""
    try:
        import nltk
        nltk.data.path.append(r"C:\Users\conno\AppData\Roaming\nltk_data")
        from nltk.corpus import wordnet as wn
    except Exception:
        return None

    syns = wn.synsets(tok)
    if not syns:
        return None
    pos = syns[0].pos()
    if pos not in ("n", "v", "a"):
        return None
    for lemma in syns[0].lemmas():
        name = lemma.name().replace("_", " ")
        if name != tok:
            return name
    return None


def compute_bonus(text_a: str, text_b: str) -> float:
    """Computa el bonus por sinónimos.

    Estrategia: busca tokens en B que no están en A, cuyo sinónimo
    SÍ está en A. Cada match suma 0.5 al numerador. El bonus total
    está limitado a R3_9_SYNONYM_BONUS (0.05).
    """
    tokens_a = set(re.findall(r"\b\w+\b", text_a.lower()))
    tokens_b = set(re.findall(r"\b\w+\b", text_b.lower()))

    if not tokens_a or not tokens_b:
        return 0.0

    extra_match = 0
    for tok_b in tokens_b:
        if len(tok_b) <= 3:
            continue
        if tok_b in tokens_a:
            continue  # Ya hay match directo
        syn = _get_synonym(tok_b)
        if syn and syn in tokens_a:
            extra_match += 1

    if extra_match == 0:
        return 0.0

    bonus = (extra_match * 0.5) / len(tokens_a | tokens_b)
    return min(bonus, R3_9_SYNONYM_BONUS)


def r3_9_synonym_rescue(
    source: str,
    response: str,
    isi_final: float,
) -> tuple[float, bool, str]:
    """Aplica el rescue si corresponde.

    Args:
        source: Texto fuente (A)
        response: Texto respuesta (B)
        isi_final: ISI del veredicto actual

    Returns:
        (isi_ajustado, rescue_activado, descripcion)
    """
    # Solo rescatar si está en zona B (borderline, no F-S ni A)
    if not (R3_9_MIN_ISI <= isi_final < R3_9_MAX_ISI):
        return isi_final, False, "No rescue needed (outside B zone)"

    bonus = compute_bonus(source, response)

    if bonus == 0.0:
        return isi_final, False, f"No synonyms found (bonus={bonus:.4f})"

    isi_adjusted = isi_final + bonus

    # No permitir que el bonus solo cruce κD
    # (si cruza κD, debe ser porque otros módulos también aportan)
    if isi_adjusted >= R3_9_MAX_ISI:
        isi_adjusted = R3_9_MAX_ISI - 0.001
        return isi_adjusted, True, (
            f"Synonym rescue capped at κD boundary: {isi_final:.4f} + {bonus:.4f} → {isi_adjusted:.4f}"
        )

    return isi_adjusted, True, (
        f"Synonym rescue active: {isi_final:.4f} + {bonus:.4f} → {isi_adjusted:.4f}"
    )