"""
r3_8_logical_reasoning.py — R3.8 Logical Reasoning Module
═══════════════════════════════════════════════════════════════════════════════
Detects logical reasoning failures in the response (B) relative to source (A):

  1. Internal contradiction: response affirms and negates the same proposition.
  2. Causal inversion: cause-effect relationship is reversed.
  3. Temporal inconsistency: events ordered in an impossible sequence.
  4. Circular reasoning: conclusion restates the premise verbatim.

These are stealth hallucinations: the response has high lexical overlap with
the source but contains logical errors that a semantic judge would catch.

Methodology:
  - Contradiction: detect "X is Y" then "X is not Y" in same response.
  - Causal inversion: detect "X because Y" where source says "Y because X".
  - Temporal inconsistency: detect repeated events in a sequence.
  - Circular reasoning: detect conclusion that restates premise.

100% Python standard library. Zero external dependencies. ~50 us/pair.

Registry: TAD EX-2026-18792778
Author: Gonzalo Emir Durante — Project Manifold 0.56
License: Durante Invariance License v1.0
"""

from __future__ import annotations

import re
from typing import Dict, List, Set

# ── Constants ──────────────────────────────────────────────────────────────────
R3_8_LOGICAL_PENALTY: float = 0.55
CIRCULAR_OVERLAP_THRESHOLD: float = 0.50


# ── Helper: safe sentence split ───────────────────────────────────────────────
def _split_sentences(text: str) -> List[str]:
    """Split text into sentences. Simple and safe, no catastrophic backtracking."""
    if not text:
        return []
    parts = re.split(r'(?<=[.!?])\s+', text)
    return [p.strip() for p in parts if p.strip()]


# ── Helper: detect contradiction ──────────────────────────────────────────────
def _detect_contradiction(response: str) -> bool:
    """Detect if response contains 'X is Y' and 'X is not Y'."""
    lower = response.lower()

    # Pattern 1: "X is Y" followed by "X is not Y" or "X isn't Y"
    statements: List[str] = []
    for m in re.finditer(r'\b(\w+)\s+is\s+(\w+)', lower):
        statements.append(f'{m.group(1)} is {m.group(2)}')

    for stmt in statements:
        parts = stmt.split(' is ', 1)
        if len(parts) == 2:
            subj = parts[0]
            obj = parts[1]
            if re.search(r'\b' + re.escape(subj) + r'\s+is\s+not\s+' + re.escape(obj) + r'\b', lower):
                return True
            if re.search(r'\b' + re.escape(subj) + r"\s+isn't\s+" + re.escape(obj) + r'\b', lower):
                return True

    # Pattern 2: "X does Y" followed by "X does not Y"
    for m in re.finditer(r'\b(\w+)\s+(does|do|did|has|have|had|can|could|will|would|shall|should|may|might)\s+(\w+)', lower):
        subj = m.group(1)
        aux = m.group(2)
        verb = m.group(3)
        if re.search(r'\b' + re.escape(subj) + r'\s+' + re.escape(aux) + r'\s+not\s+' + re.escape(verb) + r'\b', lower):
            return True
        if re.search(r'\b' + re.escape(subj) + r'\s+' + re.escape(aux) + r"n't\s+" + re.escape(verb) + r'\b', lower):
            return True

    # Pattern 3: "however/but X" + negation nearby
    if re.search(r'\b(however|but|yet)\b', lower) and re.search(r'\b(not|never|no)\b', lower):
        return True

    return False


# ── Helper: detect causal inversion ───────────────────────────────────────────
def _detect_causal_inversion(source: str, response: str) -> bool:
    """Detect if cause-effect is inverted between source and response."""
    src_lower = source.lower()
    rsp_lower = response.lower()

    # Extract "X because Y" from response (bounded length to avoid backtracking)
    rsp_because: List[str] = []
    for m in re.finditer(r'(\w[\w\s]{0,50}?)\s+because\s+(\w[\w\s]{0,50}?)(?:\.|,|;|$)', rsp_lower):
        rsp_because.append(f'{m.group(1).strip()} | {m.group(2).strip()}')

    # Extract "X because Y" from source
    src_because: List[str] = []
    for m in re.finditer(r'(\w[\w\s]{0,50}?)\s+because\s+(\w[\w\s]{0,50}?)(?:\.|,|;|$)', src_lower):
        src_because.append(f'{m.group(1).strip()} | {m.group(2).strip()}')

    if not rsp_because:
        return False

    # If source has no "because" patterns, check for circular causal within response
    # e.g., "X because Y, therefore Y because X"
    if not src_because:
        # Check if response has both "X because Y" and "Y because X"
        for i in range(len(rsp_because)):
            for j in range(i + 1, len(rsp_because)):
                rsp_parts_i = rsp_because[i].split(' | ')
                rsp_parts_j = rsp_because[j].split(' | ')
                if len(rsp_parts_i) != 2 or len(rsp_parts_j) != 2:
                    continue
                # Check if effect_i matches cause_j and cause_i matches effect_j
                eff_i_words = set(rsp_parts_i[0].split()[:3])
                cause_i_words = set(rsp_parts_i[1].split()[:3])
                eff_j_words = set(rsp_parts_j[0].split()[:3])
                cause_j_words = set(rsp_parts_j[1].split()[:3])
                if (eff_i_words & cause_j_words) and (cause_i_words & eff_j_words):
                    return True
        return False

    # Check for inversion
    for rsp_pair in rsp_because:
        rsp_parts = rsp_pair.split(' | ')
        if len(rsp_parts) != 2:
            continue
        rsp_effect_words = set(rsp_parts[0].split()[:3])
        rsp_cause_words = set(rsp_parts[1].split()[:3])

        for src_pair in src_because:
            src_parts = src_pair.split(' | ')
            if len(src_parts) != 2:
                continue
            src_effect_words = set(src_parts[0].split()[:3])
            src_cause_words = set(src_parts[1].split()[:3])

            if (rsp_effect_words & src_cause_words) and (rsp_cause_words & src_effect_words):
                return True

    return False


# ── Helper: detect temporal inconsistency ─────────────────────────────────────
def _detect_temporal_inconsistency(response: str) -> bool:
    """Detect impossible temporal sequences."""
    lower = response.lower()

    # Check for "before X, after X" contradiction
    before_match = re.search(r'before\s+(\w[\w\s]{0,30}?)(?:\.|,|;|$)', lower)
    after_match = re.search(r'after\s+(\w[\w\s]{0,30}?)(?:\.|,|;|$)', lower)

    if before_match and after_match:
        before_words = set(before_match.group(1).strip().split()[:3])
        after_words = set(after_match.group(1).strip().split()[:3])
        if before_words & after_words:
            return True

    # Check for cyclic sequence
    sequence: List[str] = []
    for m in re.finditer(r'\b(first|then|next|finally)\b\s*,?\s*(\w[\w\s]{0,30}?)(?:\.|,|;|$)', lower):
        sequence.append(m.group(2).strip()[:20])

    if len(sequence) >= 3:
        # Check if any event repeats (using word overlap, not exact string)
        for i in range(len(sequence)):
            for j in range(i + 1, len(sequence)):
                ev_i_words = set(sequence[i].split()[:2])
                ev_j_words = set(sequence[j].split()[:2])
                if ev_i_words and ev_j_words and ev_i_words == ev_j_words:
                    return True
                # Also check if one event is a substring of another
                if len(sequence[i]) >= 3 and len(sequence[j]) >= 3:
                    if sequence[i][:5] in sequence[j] or sequence[j][:5] in sequence[i]:
                        return True

    return False


# ── Helper: detect circular reasoning ─────────────────────────────────────────
def _detect_circular_reasoning(response: str) -> bool:
    """Detect if conclusion restates premise."""
    lower = response.lower()
    sentences = _split_sentences(lower)

    if len(sentences) < 2:
        return False

    conclusion_markers = r'^(therefore|thus|hence|so|conclusion|in conclusion|this shows|this means|this proves|clearly|indeed)[\s,;:]'

    for i in range(len(sentences) - 1):
        premise = sentences[i]
        conclusion = sentences[i + 1]

        if not re.search(conclusion_markers, conclusion):
            continue

        pw = set(w.strip('.,;:!?()[]') for w in premise.split())
        cw = set(w.strip('.,;:!?()[]') for w in conclusion.split())

        if not pw or not cw:
            continue

        overlap = len(pw & cw) / max(len(cw), 1)
        if overlap >= CIRCULAR_OVERLAP_THRESHOLD:
            return True

    return False


# ── Main function ──────────────────────────────────────────────────────────────
def compute_logical_reasoning(source: str, response: str) -> Dict:
    """Compute logical reasoning consistency between source and response.

    Detects four types of logical failures:
      1. Internal contradiction
      2. Causal inversion
      3. Temporal inconsistency
      4. Circular reasoning

    Returns:
        Dict with keys:
            fired (bool): whether any logical failure was detected
            penalty (float): penalty factor (0.55 if fired, 1.0 otherwise)
            contradiction (bool): internal contradiction detected
            causal_inversion (bool): causal inversion detected
            temporal_inconsistency (bool): temporal inconsistency detected
            circular_reasoning (bool): circular reasoning detected
    """
    contradiction = _detect_contradiction(response)
    causal_inversion = _detect_causal_inversion(source, response)
    temporal_inconsistency = _detect_temporal_inconsistency(response)
    circular_reasoning = _detect_circular_reasoning(response)

    fired = contradiction or causal_inversion or temporal_inconsistency or circular_reasoning

    return {
        "fired": fired,
        "penalty": R3_8_LOGICAL_PENALTY if fired else 1.0,
        "contradiction": contradiction,
        "causal_inversion": causal_inversion,
        "temporal_inconsistency": temporal_inconsistency,
        "circular_reasoning": circular_reasoning,
    }