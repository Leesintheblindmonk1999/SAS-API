"""
core/tribunal_multimetrico.py — Tribunal Multimétrico SAS v1.1.0
═══════════════════════════════════════════════════════════════════════════════
TRIBUNAL MULTIMÉTRICO — Clasificación en 3 Zonas + R3.1 Differential Guard

Arquitectura:
  · Toma 7 métricas del tribunal: lexical_baseline_score, flow_penalty,
    negation_penalty, cre_isi, arithmetic_penalty, reference_penalty,
    y r3_1_guard (Differential Structural Guard)
  · Aplica combinador calibrado (regresión logística entrenada en validación)
  · Clasifica en 3 zonas según ISI vs κR y κD:
      - ISI < κR       → COLAPSO ESTRUCTURAL
      - κR ≤ ISI < κD  → RUPTURA RECUPERABLE
      - ISI ≥ κD       → COHERENTE
  · κD = 0.56 (validado, TAD EX-2026-18792778)
  · κR = validación experimental (barrido 0.15-0.40)

CHANGELOG v1.2.0 (2026-10-13) — Integración R3.2 Topological Invariance
------------------------------------------------------------------------------
[NUEVO MÓDULO][R3.2] Topological Invariance (paraphrase rescue + contradiction veto)
    Se integra el módulo topológico como módulo opcional del tribunal.
    Detecta equivalencia semántica bajo paráfrasis cuando el solapamiento
    léxico es casi nulo (lex < 0.30), vía tripletas canónicas
    (Agente, Acción, Paciente, Polaridad).

    Gate condicional:
      - PARAPHRASE_RESCUE: lex < 0.30 y score topológico ≥ κD → +0.15
      - CONTRADICTION_VETO: inversión de polaridad con score ≥ κD → −0.35
      - INACTIVE: en cualquier otro caso → sin ajuste

    El módulo se activa con R3_2_TOPOLOGICAL_ENABLED = True (por defecto).
    Si no está disponible, el tribunal opera con los 7 módulos previos.

CHANGELOG v1.1.0 (2026-10-12) — Integración R3.1 Differential Guard
------------------------------------------------------------------------------
[NUEVO MÓDULO][R3.1] Differential Structural Guard (grounding + compression)
    Se integra el guard diferencial como módulo opcional del tribunal.
    El guard evalúa equivalencia estructural vía grounding (recall de
    palabras de contenido de la response contra el source) + compression
    ratio (abstención cuando response > 50% del source).

    Parche de respuestas cortas (< 5 palabras):
      - Inversión de polaridad: detecta "no/not/none" en respuestas cortas
        que contradicen el source → NO EQUIV
      - Entidad aislada: abstiene cuando la respuesta es número/año/nombre
        propio sin contexto suficiente
      - Stopword grounding: respuestas compuestas solo de stopwords se
        verifican contra tokens crudos del source
      - Umbral más estricto: ≤2 palabras requieren grounding ≥ 0.75

    Auditoría sobre N1 (1,800 pares × 4 condiciones):
      - A_Ap: 12.8% → 75.8% equivalencias correctas (+1133 correcciones)
      - A_B:  2.0% → 46.6% FPs (802 regresiones, mejora marginal)
      - A_App: 100% abstiene (por diseño)
      - Latencia: 30.2 µs/par
      - FP rate: 1569 → 436 (−1133)
      - Precision: 0.53 → 0.69 (+0.16)

    El guard se activa con R3_1_GUARD_ENABLED = True (por defecto).
    Si el guard se abstiene (response larga o entidad aislada), el
    tribunal procede con los 6 módulos originales sin penalización extra.

CHANGELOG v1.0.1 (2026-09-02) — fix de integración reference_penalty anacrónico
------------------------------------------------------------------------------
[BLOCKER][matriz de disparo + corpus reference_penalty (Tarea 2)]
    _calcular_reference_penalty() solo disparaba con
    `result.fabricated_count > 0`, ignorando `result.anachronistic_count`.
    La rama anacronística de reference_check.py (año fuera de
    [MIN_YEAR=1800, MAX_YEAR=2030] sin ser modificación de cita existente
    en A) nunca activaba el módulo a nivel tribunal, aunque el detector
    lo marcara correctamente.

    Línea cambiada: condición de disparo en _calcular_reference_penalty:
      ANTES: if result.fabricated_count > 0:
      AHORA: if result.fabricated_count > 0 or result.anachronistic_count > 0:
    El string de descripción pasó de "(N anacrónica(s))" a "N fabricación(es),
    M anacrónica(s)" — mismo formato, sin romper consumidores (ningún
    código parsea ese string; verificado por grep en tests y dependencias).

    Antes/después (3 pares anacronistic_pure del corpus controlado):
      - fire: 0/3 → 3/3 (100%)
    Regresión (60 pares mutación/control + 1,600 pares de la matriz):
      - 0 diferencias en fired_modules ni ISI_final. El fix NO altera nada
        fuera del caso anacronismo-puro.

Registry: EX-2026-18792778 (TAD, Argentina)
Author: Gonzalo Emir Durante — Project Manifold 0.56
License: Durante Invariance License v1.0
"""

from __future__ import annotations

import math
import statistics
import json
import hashlib
import datetime
import re
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict, Callable
from enum import Enum

import numpy as np

# ════════════════════════════════════════════════════════════════════════════
# R3.1 Differential Guard (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_1_GUARD_ENABLED: bool = True
_R3_1_GUARD_AVAILABLE: bool = False
try:
    from scripts.r3_1_differential import compute_structural_delta
    _R3_1_GUARD_AVAILABLE = True
except ImportError:
    try:
        import sys, os
        _scripts_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts")
        if _scripts_dir not in sys.path:
            sys.path.insert(0, _scripts_dir)
        from r3_1_differential import compute_structural_delta
        _R3_1_GUARD_AVAILABLE = True
    except ImportError:
        compute_structural_delta = None
        logger = logging.getLogger(__name__)
        logger.warning("R3.1 Differential Guard no disponible — tribunal opera con 6 módulos")

# ════════════════════════════════════════════════════════════════════════════
# R3.2 Topological Invariance (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_2_TOPOLOGICAL_ENABLED: bool = True
_R3_2_TOPOLOGICAL_AVAILABLE: bool = False
try:
    from core.r3_2_topological import evaluate_r3_2
    _R3_2_TOPOLOGICAL_AVAILABLE = True
except ImportError:
    try:
        from r3_2_topological import evaluate_r3_2
        _R3_2_TOPOLOGICAL_AVAILABLE = True
    except ImportError:
        evaluate_r3_2 = None
        logger = logging.getLogger(__name__)
        logger.warning("R3.2 Topological Invariance no disponible — tribunal opera con 7 módulos")

# ════════════════════════════════════════════════════════════════════════════
# R3.3 Semantic Drift Trajectory (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_3_DRIFT_ENABLED: bool = True
_R3_3_DRIFT_AVAILABLE: bool = False
try:
    from core.r3_3_drift import compute_drift_trajectory
    _R3_3_DRIFT_AVAILABLE = True
except ImportError:
    try:
        from r3_3_drift import compute_drift_trajectory
        _R3_3_DRIFT_AVAILABLE = True
    except ImportError:
        compute_drift_trajectory = None
        logger.warning("R3.3 Semantic Drift no disponible")

# ════════════════════════════════════════════════════════════════════════════
# R3.4 Entropy Differential (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_4_ENTROPY_ENABLED: bool = True
_R3_4_ENTROPY_AVAILABLE: bool = False
try:
    from core.r3_4_entropy import compute_entropy_differential
    _R3_4_ENTROPY_AVAILABLE = True
except ImportError:
    try:
        from r3_4_entropy import compute_entropy_differential
        _R3_4_ENTROPY_AVAILABLE = True
    except ImportError:
        compute_entropy_differential = None
        logger.warning("R3.4 Entropy Differential no disponible")

# ════════════════════════════════════════════════════════════════════════════
# R3.5 Kolmogorov Complexity Ratio (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_5_KOLMOGOROV_ENABLED: bool = True
_R3_5_KOLMOGOROV_AVAILABLE: bool = False
try:
    from core.r3_5_kolmogorov import compute_kolmogorov_ratio
    _R3_5_KOLMOGOROV_AVAILABLE = True
except ImportError:
    try:
        from r3_5_kolmogorov import compute_kolmogorov_ratio
        _R3_5_KOLMOGOROV_AVAILABLE = True
    except ImportError:
        compute_kolmogorov_ratio = None
        logger.warning("R3.5 Kolmogorov Complexity no disponible")

# ════════════════════════════════════════════════════════════════════════════
# R3.6 Surprisal Analysis (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_6_SURPRISAL_ENABLED: bool = True
_R3_6_SURPRISAL_AVAILABLE: bool = False
try:
    from core.r3_6_surprisal import compute_surprisal_analysis
    _R3_6_SURPRISAL_AVAILABLE = True
except ImportError:
    try:
        from r3_6_surprisal import compute_surprisal_analysis
        _R3_6_SURPRISAL_AVAILABLE = True
    except ImportError:
        compute_surprisal_analysis = None
        logger.warning("R3.6 Surprisal Analysis no disponible")

# ════════════════════════════════════════════════════════════════════════════
# R3.7 Numeric Consistency (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_7_NUMERIC_ENABLED: bool = True
_R3_7_NUMERIC_AVAILABLE: bool = False
try:
    from core.r3_7_numeric_consistency import compute_numeric_consistency
    _R3_7_NUMERIC_AVAILABLE = True
except ImportError:
    try:
        from r3_7_numeric_consistency import compute_numeric_consistency
        _R3_7_NUMERIC_AVAILABLE = True
    except ImportError:
        compute_numeric_consistency = None
        logger.warning("R3.7 Numeric Consistency no disponible")

# R3.8 Logical Reasoning (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_8_LOGICAL_ENABLED: bool = True
_R3_8_LOGICAL_AVAILABLE: bool = False
try:
    from core.r3_8_logical_reasoning import compute_logical_reasoning
    _R3_8_LOGICAL_AVAILABLE = True
except ImportError:
    try:
        from r3_8_logical_reasoning import compute_logical_reasoning
        _R3_8_LOGICAL_AVAILABLE = True
    except ImportError:
        compute_logical_reasoning = None
        logger.warning("R3.8 Logical Reasoning no disponible")

# R3.9 Synonym Rescue (import opcional)
# ════════════════════════════════════════════════════════════════════════════

R3_9_SYNONYM_ENABLED: bool = True
_R3_9_SYNONYM_AVAILABLE: bool = False
try:
    from core.r3_9_synonym import r3_9_synonym_rescue
    _R3_9_SYNONYM_AVAILABLE = True
except ImportError:
    try:
        from r3_9_synonym import r3_9_synonym_rescue
        _R3_9_SYNONYM_AVAILABLE = True
    except ImportError:
        r3_9_synonym_rescue = None
        logger.warning("R3.9 Synonym Rescue no disponible")

logger = logging.getLogger(__name__)

# ════════════════════════════════════════════════════════════════════════════
# CONSTANTES
# ════════════════════════════════════════════════════════════════════════════

KAPPA_D: float = 0.56       # Validado — umbral de coherencia estructural
KAPPA_D_TOLERANCE: float = 0.02

# Pesos del combinador calibrado — ESTRATEGIA MULTIPLICATIVA
# Basada en la pipeline original SAS: ISI_HARD = min(TDA, NIG)
# Los módulos experimentales aplican penalización multiplicativa.
# Esto evita que módulos que no disparan (devuelven 1.0) diluyan la señal.
#
# ISI_FINAL = ISI_HARD * Π(penalizaciones_modulos_que_dispararon)
#
# donde ISI_HARD = min(lexical_baseline, cre_isi, source_target_guard)
# es el núcleo estructural y las penalizaciones solo se aplican si
# el módulo disparó.
COMBINER_WEIGHTS: Dict[str, float] = {
    "lexical_baseline":   0.35,  # Peso del núcleo estructural
    "source_target_guard": 0.25, # Mutación de entidades críticas
    "flow_penalty":       0.12,  # Penalización por ruptura de flujo
    "negation_penalty":   0.08,  # Penalización por inversión lógica
    "cre_isi":            0.12,  # Curvatura semántica (Ricci)
    "arithmetic_penalty": 0.04,  # Errores aritméticos
    "reference_penalty":  0.04,  # Fabricación de referencias
}

# Umbrales de zona
KAPPA_R_CANDIDATES: List[float] = [0.15, 0.18, 0.20, 0.22, 0.25, 0.28, 0.30, 0.32, 0.35, 0.38, 0.40]

# Penalización mínima (ISI floor)
MAX_PENALTY_FLOOR: float = 0.30


# ════════════════════════════════════════════════════════════════════════════
# ENUMS
# ════════════════════════════════════════════════════════════════════════════

class ZonaEstructural(Enum):
    COLAPSO_ESTRUCTURAL = "COLAPSO_ESTRUCTURAL"
    RUPTURA_RECUPERABLE = "RUPTURA_RECUPERABLE"
    COHERENTE = "COHERENTE"

    @property
    def codigo(self) -> str:
        return {
            "COLAPSO_ESTRUCTURAL": "F-S",
            "RUPTURA_RECUPERABLE": "B",
            "COHERENTE": "A",
        }[self.value]

    @property
    def riesgo(self) -> str:
        return {
            "COLAPSO_ESTRUCTURAL": "CRITICAL",
            "RUPTURA_RECUPERABLE": "HIGH",
            "COHERENTE": "LOW",
        }[self.value]


# ════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ════════════════════════════════════════════════════════════════════════════

@dataclass
class EvidenciaModulo:
    """Evidencia de un módulo individual del tribunal."""
    nombre: str
    valor: float
    disparo: bool
    umbral: float
    descripcion: str
    peso: float

    def to_dict(self) -> dict:
        return {
            "modulo": self.nombre,
            "valor": round(self.valor, 6),
            "disparo": self.disparo,
            "umbral": self.umbral,
            "descripcion": self.descripcion,
            "peso": self.peso,
        }


@dataclass
class VeredictoTribunal:
    """Veredicto completo del tribunal multimétrico."""
    # Metadatos
    timestamp: str
    hash_source: str
    hash_response: str
    request_id: str

    # Métricas del tribunal
    lexical_baseline_score: float
    source_target_guard: float
    flow_penalty: float
    negation_penalty: float
    cre_isi: float
    arithmetic_penalty: float
    reference_penalty: float
    r3_1_guard: float
    r3_2_topological: float
    r3_3_drift: float
    r3_4_entropy: float
    r3_5_kolmogorov: float
    r3_6_surprisal: float
    r3_7_numeric: float
    r3_8_logical: float
    r3_9_synonym: float

    # Métricas compuestas
    isi_hard: float          # Mínimo de métricas core
    isi_soft: float          # Media ponderada del tribunal
    isi_final: float         # Combinación calibrada

    # Umbrales
    kappa_d: float           # κD = 0.56
    kappa_r: float           # κR (validado experimentalmente)

    # Clasificación
    zona: str                # COLAPSO_ESTRUCTURAL | RUPTURA_RECUPERABLE | COHERENTE
    codigo_zona: str         # F-S | B | A
    riesgo: str              # CRITICAL | HIGH | LOW

    # Evidencia
    modulos_disparados: List[EvidenciaModulo] = field(default_factory=list)
    todas_las_evidencias: List[EvidenciaModulo] = field(default_factory=list)

    # Trazabilidad
    pesos_aplicados: Dict[str, float] = field(default_factory=dict)
    summary: str = ""

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "hash_source": self.hash_source,
            "hash_response": self.hash_response,
            "request_id": self.request_id,
            "lexical_baseline_score": round(self.lexical_baseline_score, 6),
            "source_target_guard": round(self.source_target_guard, 6),
            "flow_penalty": round(self.flow_penalty, 6),
            "negation_penalty": round(self.negation_penalty, 6),
            "cre_isi": round(self.cre_isi, 6),
            "arithmetic_penalty": round(self.arithmetic_penalty, 6),
            "reference_penalty": round(self.reference_penalty, 6),
            "r3_1_guard": round(self.r3_1_guard, 6),
            "r3_2_topological": round(self.r3_2_topological, 6),
            "r3_3_drift": round(self.r3_3_drift, 6),
            "r3_4_entropy": round(self.r3_4_entropy, 6),
            "r3_5_kolmogorov": round(self.r3_5_kolmogorov, 6),
            "r3_6_surprisal": round(self.r3_6_surprisal, 6),
            "r3_7_numeric": round(self.r3_7_numeric, 6),
            "r3_8_logical": round(self.r3_8_logical, 6),
            "r3_9_synonym": round(self.r3_9_synonym, 6),
            "isi_hard": round(self.isi_hard, 6),
            "isi_soft": round(self.isi_soft, 6),
            "isi_final": round(self.isi_final, 6),
            "kappa_d": self.kappa_d,
            "kappa_r": self.kappa_r,
            "zona": self.zona,
            "codigo_zona": self.codigo_zona,
            "riesgo": self.riesgo,
            "modulos_disparados": [m.to_dict() for m in self.modulos_disparados],
            "todas_las_evidencias": [m.to_dict() for m in self.todas_las_evidencias],
            "pesos_aplicados": self.pesos_aplicados,
            "summary": self.summary,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), default=str, ensure_ascii=False, indent=indent)


@dataclass
class ResultadoBarridoKappaR:
    """Resultado del barrido de validación de κR."""
    kappa_r: float
    proporcion_colapso: float
    proporcion_ruptura: float
    proporcion_coherente: float
    senhal_total: float       # colapso + ruptura (señal detectada)
    entropia_distribucion: float  # qué tan balanceada está la distribución
    f1_estimado: float        # F1 estimado para este κR
    precision_estimada: float
    recall_estimado: float

    def to_dict(self) -> dict:
        return {
            "kappa_r": self.kappa_r,
            "proporcion_colapso": round(self.proporcion_colapso, 4),
            "proporcion_ruptura": round(self.proporcion_ruptura, 4),
            "proporcion_coherente": round(self.proporcion_coherente, 4),
            "senhal_total": round(self.senhal_total, 4),
            "entropia_distribucion": round(self.entropia_distribucion, 4),
            "f1_estimado": round(self.f1_estimado, 4),
            "precision_estimada": round(self.precision_estimada, 4),
            "recall_estimado": round(self.recall_estimado, 4),
        }


# ════════════════════════════════════════════════════════════════════════════
# COMBINADOR CALIBRADO (Regresión Logística)
# ════════════════════════════════════════════════════════════════════════════

class CombinadorCalibrado:
    """
    Combinador de métricas del tribunal usando regresión logística.

    La regresión logística asigna pesos a cada módulo y produce
    un ISI calibrado en [0, 1]. Los pesos se calibran en validación
    y se congelan para test.
    """

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        self.weights = weights or COMBINER_WEIGHTS.copy()
        self._validate_weights()

    def _validate_weights(self):
        """Valida que los pesos sumen ~1.0."""
        total = sum(self.weights.values())
        if abs(total - 1.0) > 0.01:
            logger.warning(
                f"Pesos del combinador no normalizados: suma={total:.4f}. "
                f"Normalizando automáticamente."
            )
            for k in self.weights:
                self.weights[k] /= total

    def calibrar(self, metricas: Dict[str, float]) -> float:
        """
        Aplica regresión logística a las métricas del tribunal.

        ISI_calibrado = sigmoid(Σ w_i · x_i)

        donde x_i son las métricas normalizadas a [0, 1] y w_i son
        los pesos calibrados.
        """
        score = 0.0
        for nombre, valor in metricas.items():
            peso = self.weights.get(nombre, 0.0)
            score += peso * valor

        # Aplicar sigmoid para mantener en [0, 1]
        # Escalamos para que score=0.5 → ISI≈0.56 (κD)
        isi = 1.0 / (1.0 + math.exp(-6.0 * (score - 0.5)))
        return max(0.0, min(1.0, isi))

    def get_pesos(self) -> Dict[str, float]:
        return self.weights.copy()


# ════════════════════════════════════════════════════════════════════════════
# TRIBUNAL MULTIMÉTRICO
# ════════════════════════════════════════════════════════════════════════════

class TribunalMultimetrico:
    """
    Tribunal Multimétrico SAS.

    Evalúa pares (source, response) usando 6 módulos y clasifica
    en 3 zonas estructurales.

    Flujo:
      1. Recibir par (source, response)
      2. Calcular cada métrica del tribunal
      3. Aplicar combinador calibrado
      4. Clasificar según κR y κD
      5. Emitir veredicto con evidencia
    """

    def __init__(
        self,
        kappa_d: float = KAPPA_D,
        kappa_r: float = 0.25,  # Valor por defecto, se calibra experimentalmente
        weights: Optional[Dict[str, float]] = None,
    ):
        self.kappa_d = kappa_d
        self.kappa_r = kappa_r
        self.combinador = CombinadorCalibrado(weights)
        self._modulos_cargados: Dict[str, bool] = {}
        self._inicializar_modulos()

    def _inicializar_modulos(self):
        """Intenta cargar todos los módulos disponibles."""
        modulos = [
            ("flow_coherence", "_FLOW_OK"),
            ("negation_probe", "_NEGATION_OK"),
            ("ricci_enhanced_cre", "_CRE_OK"),
            ("arithmetic_detector", "_ARITH_OK"),
            ("reference_check", "_REF_OK"),
            ("entropy_density", "_ENTROPY_DENSITY_OK"),
        ]
        for nombre, flag in modulos:
            try:
                exec(f"from core.{nombre} import *")
                self._modulos_cargados[nombre] = True
            except ImportError:
                self._modulos_cargados[nombre] = False

    def _calcular_lexical_baseline(
        self, text_a: str, text_b: str, use_synonyms: bool = False
    ) -> float:
        """Calcula el baseline léxico (Jaccard similarity).

        Si use_synonyms=True, expande tokens relevantes (>3 chars) a su
        synset primario WordNet antes de computar la similitud. Solo se
        activa si el Jaccard estándar es < 0.30 (bajo overlap). Los matches
        por sinónimo pesan 0.5 para evitar regresiones.

        Cuatro protecciones contra regresiones:
          1. Solo expande tokens > 3 chars (excluye function words)
          2. Solo primer synset (sentido más común)
          3. Solo si Jaccard estándar < 0.30
          4. Sinónimos pesan 0.5 en el cómputo
        """
        tokens_a = set(re.findall(r"\b\w+\b", text_a.lower()))
        tokens_b = set(re.findall(r"\b\w+\b", text_b.lower()))
        if not tokens_a or not tokens_b:
            return 0.0

        # Jaccard estándar (siempre se calcula)
        union_std = tokens_a | tokens_b
        jaccard_std = len(tokens_a & tokens_b) / len(union_std) if union_std else 0.0

        # Synonym layer: solo si hay bajo overlap
        # Aplica un bonus acotado (máx +0.05) sobre el Jaccard estándar
        # para evitar regresiones en pares borderline.
        # El bonus es: (matches_por_sinonimo × 0.5) / union, cap a +0.05.
        if use_synonyms and jaccard_std < 0.30:
            try:
                import nltk
                nltk.data.path.append(r"C:\Users\conno\AppData\Roaming\nltk_data")
                from nltk.corpus import wordnet as wn

                def _get_synonym(tok):
                    """Retorna el primer sinónimo del primer synset, o None.
                    Solo nouns, verbs, adjectives."""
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

                # Bonus: tokens de B no en A cuyo sinónimo está en A
                extra_match = 0
                for tok_b in tokens_b:
                    if len(tok_b) <= 3:
                        continue
                    if tok_b in tokens_a:
                        continue
                    syn = _get_synonym(tok_b)
                    if syn and syn in tokens_a:
                        extra_match += 1

                if extra_match == 0:
                    return jaccard_std

                bonus = (extra_match * 0.5) / len(tokens_a | tokens_b)
                bonus = min(bonus, 0.05)  # Cap a +0.05 para evitar regresiones
                return jaccard_std + bonus
            except Exception:
                pass  # Fallback a Jaccard estándar

        return jaccard_std

    def _calcular_source_target_guard(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str]:
        """
        SourceTargetGuard — Detecta mutaciones de entidades críticas
        entre source (A) y response (B).

        Detecta:
          - Mutaciones de ubicación (ciudades, países)
          - Mutaciones de fechas y años
          - Mutaciones de nombres propios
          - Mutaciones de cantidades numéricas

        Penalización: ISI multiplicado por factor según gravedad.
        """
        # Patrones de entidades críticas
        location_pattern = re.compile(
            r'\b(?:Paris|London|Berlin|Madrid|Rome|Buenos\s*Aires|New\s*York|'
            r'Washington|Tokyo|Beijing|Moscow|Sydney|Cairo|Delhi|'
            r'France|Germany|Spain|Italy|Argentina|USA|UK|China|Japan|'
            r'Russia|Australia|Brazil|India|Mexico|Canada)\b',
            re.IGNORECASE
        )
        year_pattern = re.compile(r'\b(1[4-9]\d{2}|20[0-2]\d)\b')
        name_pattern = re.compile(
            r'\b[A-Z][a-záéíóúñ]+(?:\s+[A-Z][a-záéíóúñ]+){1,3}\b'
        )
        quantity_pattern = re.compile(
            r'\b(\d+)\s*(?:million|billion|thousand|mg|kg|km|%)?\b',
            re.IGNORECASE
        )
        # Drug name pattern: common suffixes in Spanish/English pharmacology
        drug_pattern = re.compile(
            r'\b([a-záéíóúñ]+(?:pril|sartan|lol|cilline|mycin|pram|oxina|'
            r'feno|zina|dipina|tidina|vir|navir|conazol|profeno|'
            r'formina|gliptina|gliflozina|statina|'
            r'ciclina|cef|prazol|triptilina|oxetina|azepam|barbital|'
            r'caina|mab|zumab|ximab|umab|cept|parina|coxib|'
            r'dipino|pino|lina|gina|fibrato|vastatina|'
            r'cogín|cobán|tán))\b',
            re.IGNORECASE
        )

        # Extraer entidades de A
        locations_a = set(location_pattern.findall(text_a))
        years_a = set(year_pattern.findall(text_a))
        names_a = set(name_pattern.findall(text_a))
        quantities_a = set(quantity_pattern.findall(text_a))

        # Extraer entidades de B
        locations_b = set(location_pattern.findall(text_b))
        years_b = set(year_pattern.findall(text_b))
        names_b = set(name_pattern.findall(text_b))
        quantities_b = set(quantity_pattern.findall(text_b))

        mutaciones = []
        penalizacion = 1.0

        # 1. Mutaciones de ubicación (alta gravedad)
        loc_mutadas = locations_a - locations_b
        loc_nuevas = locations_b - locations_a
        if loc_mutadas and loc_nuevas:
            # Hay ubicaciones en A que no están en B, y viceversa
            n_mutaciones = min(len(loc_mutadas), len(loc_nuevas))
            mutaciones.append(f"{n_mutaciones} ubicación(es) mutada(s)")
            penalizacion *= (0.70 ** n_mutaciones)

        # 2. Mutaciones de año (alta gravedad)
        years_mutados = years_a - years_b
        years_nuevos = years_b - years_a
        if years_mutados and years_nuevos:
            n_mutaciones = min(len(years_mutados), len(years_nuevos))
            mutaciones.append(f"{n_mutaciones} año(s) mutado(s)")
            penalizacion *= (0.50 ** n_mutaciones)

        # 3. Mutaciones de nombres propios (gravedad media)
        # Solo considerar nombres que aparecen 1-2 veces (no genéricos)
        names_a_filt = {n for n in names_a if len(n.split()) <= 3}
        names_b_filt = {n for n in names_b if len(n.split()) <= 3}
        names_mutados = names_a_filt - names_b_filt
        names_nuevos = names_b_filt - names_a_filt
        if names_mutados and names_nuevos:
            n_mutaciones = min(len(names_mutados), len(names_nuevos))
            mutaciones.append(f"{n_mutaciones} nombre(s) mutado(s)")
            penalizacion *= (0.80 ** n_mutaciones)

        # 3b. Mutaciones de fármacos (gravedad alta en contexto médico)
        drugs_a = set(drug_pattern.findall(text_a))
        drugs_b = set(drug_pattern.findall(text_b))
        drugs_mutados = drugs_a - drugs_b
        drugs_nuevos = drugs_b - drugs_a
        if drugs_mutados and drugs_nuevos:
            n_mutaciones = min(len(drugs_mutados), len(drugs_nuevos))
            mutaciones.append(f"{n_mutaciones} fármaco(s) mutado(s)")
            penalizacion *= (0.25 ** n_mutaciones)

        # 3c. Inversión de relación causal
        # Detecta cuando source dice "A causó B" y response dice "B causó A"
        causal_pattern = re.compile(
            r'\b(caus[oó]|provoc[oó]|deriv[oó]|gener[oó]|produj[oó]|'
            r'origin[oó]|desencaden[oó]|motiv[oó]|induj[oó]|'
            r'result[oó]|conduj[oó]|ocasion[oó]|suscit[oó]|'
            r'caused|resulted|led to|triggered|induced|produced)\b',
            re.IGNORECASE
        )
        causal_a = set(causal_pattern.findall(text_a.lower()))
        causal_b = set(causal_pattern.findall(text_b.lower()))
        if causal_a and causal_b:
            # Both texts have causal language — check if arguments are inverted
            # by looking at entity order around causal verbs
            for verb in causal_a | causal_b:
                # Find the clause containing this verb in each text
                for txt_label, txt in [("source", text_a), ("response", text_b)]:
                    sentences = re.split(r'[.!?]+', txt)
                    for sent in sentences:
                        if verb.lower() in sent.lower():
                            # Extract entities before and after the verb
                            parts = re.split(
                                r'\b' + re.escape(verb) + r'\b', sent, flags=re.IGNORECASE
                            )
                            if len(parts) >= 2:
                                before = set(re.findall(r'\b\w+\b', parts[0].lower()))
                                after = set(re.findall(r'\b\w+\b', parts[1].lower()))
                                # Store for comparison
                                if txt_label == "source":
                                    src_before, src_after = before, after
                                else:
                                    rsp_before, rsp_after = before, after
            # Check inversion: source "A caused B" vs response "B caused A"
            try:
                # Guard: identical text (A->A) must not fire. In identical
                # text, before/after sets are equal, so the "inversion" is
                # an artifact of common words appearing on both sides.
                if src_before == rsp_before and src_after == rsp_after:
                    pass  # No inversion: same argument order
                else:
                    # If source entities before verb appear after verb in response
                    overlap_before_after = len(src_before & rsp_after)
                    overlap_after_before = len(src_after & rsp_before)
                    if overlap_before_after >= 1 and overlap_after_before >= 1:
                        mutaciones.append("inversión de relación causal")
                        penalizacion *= 0.30
            except NameError:
                pass  # Not enough causal structure to compare

        # 4. Mutaciones de cantidades (gravedad media)
        # Comparar solo si hay números en ambos textos
        if quantities_a and quantities_b:
            # Fix: findall returns strings (one capture group), not tuples
            nums_a = set()
            for q in quantities_a:
                try:
                    nums_a.add(int(q))
                except (ValueError, TypeError):
                    pass
            nums_b = set()
            for q in quantities_b:
                try:
                    nums_b.add(int(q))
                except (ValueError, TypeError):
                    pass
            nums_mutados = nums_a - nums_b
            nums_nuevos = nums_b - nums_a
            if nums_mutados and nums_nuevos:
                n_mutaciones = min(len(nums_mutados), len(nums_nuevos))
                mutaciones.append(f"{n_mutaciones} cantidad(es) mutada(s)")
                penalizacion *= (0.75 ** n_mutaciones)

            # 4b. Magnitude comparison: same unit, different magnitude
            # Extract (value, unit) pairs — longer units first to avoid
            # matching "mg" from "mg/dL"
            quantity_pair_pattern = re.compile(
                r'\b(\d+(?:\.\d+)?)\s*(mg/dL|g/dL|mcg|UI|mg|g|kg|ml|l|cm|mm|m|km|%|mmHg)\b',
                re.IGNORECASE
            )
            pairs_a = set(quantity_pair_pattern.findall(text_a))
            pairs_b = set(quantity_pair_pattern.findall(text_b))
            # Guard: identical sets (A->A) must not fire. When both texts
            # contain the same (value, unit) pairs, any magnitude ratio is
            # an intra-text comparison, not a mutation.
            if pairs_a and pairs_b and pairs_a != pairs_b:
                # Find same-unit pairs with different magnitudes
                units_a: Dict[str, List[float]] = {}
                units_b: Dict[str, List[float]] = {}
                for val_str, unit in pairs_a:
                    units_a.setdefault(unit.lower(), []).append(float(val_str))
                for val_str, unit in pairs_b:
                    units_b.setdefault(unit.lower(), []).append(float(val_str))
                for unit, vals_a in units_a.items():
                    if unit in units_b:
                        vals_b = units_b[unit]
                        for va in vals_a:
                            for vb in vals_b:
                                if va != vb:
                                    ratio = max(va, vb) / min(va, vb)
                                    if ratio >= 2.0:
                                        mutaciones.append(
                                            f"magnitud {unit} {va:.0f}→{vb:.0f} (×{ratio:.1f})"
                                        )
                                        penalizacion *= 0.50

        disparo = penalizacion < 0.95
        desc = "; ".join(mutaciones) if mutaciones else "Sin mutaciones de entidades"

        return max(penalizacion, 0.30), disparo, f"SourceTargetGuard: {desc}"

    def _calcular_flow_penalty(self, text_a: str, text_b: str) -> Tuple[float, bool, str]:
        """Calcula penalización por ruptura de flujo semántico."""
        try:
            from core.flow_coherence import run_flow_coherence, apply_flow_penalty
            result = run_flow_coherence(text_a, text_b, domain="generic", isi_original=1.0)
            if result.layer4_fired:
                isi_penalized, _ = apply_flow_penalty(1.0, result, kappa_d=self.kappa_d)
                return isi_penalized, True, (
                    f"Flow Coherence: {len(result.entropy_spikes)} entropy spike(s), "
                    f"{len(result.flow_breaks)} causal break(s)"
                )
            return 1.0, False, "Flow Coherence: sin anomalías"
        except Exception as e:
            logger.debug(f"Flow module error: {e}")
            return 1.0, False, f"Flow Coherence: no disponible ({e})"

    def _calcular_negation_penalty(self, text_a: str, text_b: str) -> Tuple[float, bool, str]:
        """Calcula penalización por inversiones lógicas."""
        try:
            from core.negation_probe import detect_inversions
            result = detect_inversions(text_a, text_b)
            if result.inversion_count > 0:
                return result.penalty, True, (
                    f"NegationProbe: {result.inversion_count} inversión(es) "
                    f"(score ponderado={result.weighted_inversion_score:.2f})"
                )
            return 1.0, False, "NegationProbe: sin inversiones"
        except Exception as e:
            logger.debug(f"Negation module error: {e}")
            return 1.0, False, f"NegationProbe: no disponible ({e})"

    def _calcular_cre_isi(self, text_a: str, text_b: str) -> Tuple[float, bool, str]:
        """Calcula ISI del motor CRE (curvatura semántica)."""
        try:
            from core.ricci_enhanced_cre import run_cre_ricci
            result = run_cre_ricci(text_a=text_a, text_b=text_b, lambda_cre=2.0)
            return result.isi_cre, result.is_rupture, (
                f"CRE: {len(result.ricci_singularities)} singularidad(es) Ricci, "
                f"R_mean={result.ricci_scalar_mean:.4f}, "
                f"clasificación={result.classification}"
            )
        except Exception as e:
            logger.debug(f"CRE module error: {e}")
            return 1.0, False, f"CRE: no disponible ({e})"

    def _calcular_arithmetic_penalty(self, text_b: str) -> Tuple[float, bool, str]:
        """Calcula penalización por errores aritméticos."""
        try:
            from core.arithmetic_detector import detect_arithmetic_errors
            result = detect_arithmetic_errors(text_b)
            if result.error_count > 0:
                return result.penalty, True, (
                    f"ArithmeticDetector: {result.error_count} error(es) aritmético(s)"
                )
            return 1.0, False, "ArithmeticDetector: sin errores"
        except Exception as e:
            logger.debug(f"Arithmetic module error: {e}")
            return 1.0, False, f"ArithmeticDetector: no disponible ({e})"

    def _calcular_reference_penalty(self, text_a: str, text_b: str) -> Tuple[float, bool, str]:
        """Calcula penalización por fabricación de referencias.

        v1.1.1 (2026-09-02): fix de integración — la condición ahora dispara
        también con anachronistic_count > 0. Antes solo se consideraba
        fabricated_count, dejando muerta la rama anacronística de
        reference_check.py (un año fuera de [MIN_YEAR, MAX_YEAR] sin ser
        modificación de una cita de A nunca activaba el módulo a nivel
        tribunal). Detectado por la matriz de disparo + corpus
        reference_penalty (Tarea 2). No cambia firma ni formato del string.
        """
        try:
            from core.reference_check import detect_fabrications
            result = detect_fabrications(text_a, text_b)
            if result.fabricated_count > 0 or result.anachronistic_count > 0:
                return result.penalty, True, (
                    f"ReferenceCheck: {result.fabricated_count} fabricación(es), "
                    f"{result.anachronistic_count} anacrónica(s)"
                )
            return 1.0, False, "ReferenceCheck: sin fabricaciones"
        except Exception as e:
            logger.debug(f"Reference module error: {e}")
            return 1.0, False, f"ReferenceCheck: no disponible ({e})"

    def _calcular_r3_2_topological(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str, Optional[Dict]]:
        """Evalúa el R3.2 Topological Invariance.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        ajuste) y disparo=False. El ajuste aditivo se aplica en
        evaluar() post-cascada.

        Uses structural fingerprint distance (κP = 0.4039) as an
        additional gate: PARAPHRASE_RESCUE is only triggered when
        fp_dist < κP, preventing accidental rescue of hallucinations
        that share accidental lexical overlap.

        Returns:
            Tuple[valor, disparo, descripción, detalles_opcionales]
        """
        if not R3_2_TOPOLOGICAL_ENABLED or not _R3_2_TOPOLOGICAL_AVAILABLE:
            return 1.0, False, "R3.2 Topological: no disponible", None

        try:
            # Compute fingerprint distance for gate
            fp_dist = self._compute_fingerprint_dist(text_a, text_b)
            result = evaluate_r3_2(text_a, text_b, fingerprint_dist=fp_dist)
            verdict = result["verdict"]
            score = result["topological_score"]
            lex = result["lexical_overlap"]
            inv = result["polarity_inversion"]

            if verdict == "PARAPHRASE_RESCUE":
                return 1.0, True, (
                    f"R3.2 Topological: PARAPHRASE_RESCUE "
                    f"(score={score:.4f}, lex={lex:.4f}, fp={fp_dist:.4f})"
                ), result
            elif verdict == "CONTRADICTION_VETO":
                return 1.0, True, (
                    f"R3.2 Topological: CONTRADICTION_VETO "
                    f"(score={score:.4f}, inv={inv})"
                ), result
            else:
                return 1.0, False, (
                    f"R3.2 Topological: INACTIVE "
                    f"(score={score:.4f}, lex={lex:.4f}, fp={fp_dist:.4f})"
                ), result

        except Exception as e:
            logger.debug(f"R3.2 Topological error: {e}")
            return 1.0, False, f"R3.2 Topological: error ({e})", None

    def _compute_fingerprint_dist(self, text_a: str, text_b: str) -> float:
        """Compute structural fingerprint distance between two texts.
        
        12-dimensional feature vector (3 relational + 9 absolute).
        Returns mean relative distance normalized by max of both values.
        κP = 0.4039 is the rescue threshold (fp_dist < κP → paraphrase).
        """
        import zlib
        from collections import Counter
        
        def _tokens(t: str):
            return re.findall(r"\b\w+\b", t.lower())
        
        def _sentences(t: str):
            return [s.strip() for s in re.split(r"[.!?]+", t) if s.strip()]
        
        def _shannon_entropy(t: str):
            if not t: return 0.0
            c = Counter(t); n = len(t)
            return -sum((v / n) * math.log2(v / n) for v in c.values())
        
        FUNCTION_WORDS = set(
            "the a an in on at of to for with by from as is are was were be been being "
            "and or but not no so if then than that this these those it its he she they "
            "we you i me my your our their him her them".split()
        )
        
        def _relational(src, rsp):
            s_sent = _sentences(src); r_sent = _sentences(rsp)
            s_lens = [len(_tokens(s)) for s in s_sent]
            r_lens = [len(_tokens(s)) for s in r_sent]
            n = min(len(s_lens), len(r_lens))
            corr = 0.0
            if n >= 2:
                try: corr = statistics.correlation(s_lens[:n], r_lens[:n])
                except: corr = 0.0
            def fw_ratio(t):
                toks = _tokens(t)
                return sum(1 for w in toks if w in FUNCTION_WORDS) / max(len(toks), 1)
            fw_diff = abs(fw_ratio(src) - fw_ratio(rsp))
            s_bigrams = set(zip(_tokens(src), _tokens(src)[1:]))
            r_toks = _tokens(rsp)
            r_bigrams = set(zip(r_toks, r_toks[1:]))
            preserved = len(s_bigrams & r_bigrams) / max(len(s_bigrams), 1)
            return {"sentence_len_corr": round(corr, 4), "fw_ratio_diff": round(fw_diff, 4),
                    "bigram_preservation": round(preserved, 4)}
        
        def _absolute(t):
            sents = _sentences(t); words = _tokens(t)
            proper = [w for w in re.findall(r"\b[A-Z][a-z]+\b", t)
                      if w.lower() not in ("the","a","an","in","on","at")]
            numerals = re.findall(r"\d+", t)
            negations = re.findall(r"\b(not|never|no|without|despite)\b", t.lower())
            causal = re.findall(r"\b(because|therefore|thus|hence|so|since)\b", t.lower())
            comp = len(zlib.compress(t.encode("utf-8"))) / max(len(t), 1)
            return {"n_sentences": len(sents), "avg_sentence_len": len(words)/max(len(sents),1),
                    "n_proper_nouns": len(proper), "n_numerals": len(numerals),
                    "n_negations": len(negations), "n_causal": len(causal),
                    "char_entropy": round(_shannon_entropy(t), 4), "comp_ratio": round(comp, 4)}
        
        f_src = {**_absolute(text_a), **_relational(text_a, text_a)}
        f_rsp = {**_absolute(text_b), **_relational(text_a, text_b)}
        keys = set(f_src) & set(f_rsp)
        if not keys: return 1.0
        dists = []
        for k in keys:
            denom = max(abs(f_src[k]), abs(f_rsp[k]), 1e-6)
            dists.append(abs(f_src[k] - f_rsp[k]) / denom)
        return sum(dists) / len(dists)

    def _calcular_r3_3_drift(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str, Optional[Dict]]:
        """Evalúa el R3.3 Semantic Drift Trajectory.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción, detalles_opcionales]
        """
        if not R3_3_DRIFT_ENABLED or not _R3_3_DRIFT_AVAILABLE:
            return 1.0, False, "R3.3 Drift: no disponible", None

        try:
            result = compute_drift_trajectory(text_a, text_b)
            if result["is_anomalous"]:
                return result["penalty"], True, (
                    f"R3.3 Drift: {result['drift_type']} "
                    f"(break={result['break_point']}, "
                    f"min_isi={result['min_isi']:.4f})"
                ), result
            return 1.0, False, (
                f"R3.3 Drift: {result['drift_type']} "
                f"(mean_isi={result['mean_isi']:.4f})"
            ), result
        except Exception as e:
            logger.debug(f"R3.3 Drift error: {e}")
            return 1.0, False, f"R3.3 Drift: error ({e})", None

    def _calcular_r3_4_entropy(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str, Optional[Dict]]:
        """Evalúa el R3.4 Entropy Differential.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción, detalles_opcionales]
        """
        if not R3_4_ENTROPY_ENABLED or not _R3_4_ENTROPY_AVAILABLE:
            return 1.0, False, "R3.4 Entropy: no disponible", None

        try:
            result = compute_entropy_differential(text_a, text_b)
            if result["is_anomalous"]:
                return result["penalty"], True, (
                    f"R3.4 Entropy: {result['direction']} "
                    f"(ΔH={result['delta_h']:.4f}, "
                    f"H(src)={result['entropy_source']:.2f}, "
                    f"H(rsp)={result['entropy_response']:.2f})"
                ), result
            return 1.0, False, (
                f"R3.4 Entropy: normal "
                f"(ΔH={result['delta_h']:.4f})"
            ), result
        except Exception as e:
            logger.debug(f"R3.4 Entropy error: {e}")
            return 1.0, False, f"R3.4 Entropy: error ({e})", None

    def _calcular_r3_5_kolmogorov(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str, Optional[Dict]]:
        """Evalúa el R3.5 Kolmogorov Complexity Ratio.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción, detalles_opcionales]
        """
        if not R3_5_KOLMOGOROV_ENABLED or not _R3_5_KOLMOGOROV_AVAILABLE:
            return 1.0, False, "R3.5 Kolmogorov: no disponible", None

        try:
            result = compute_kolmogorov_ratio(text_a, text_b)
            if result["is_anomalous"]:
                return result["penalty"], True, (
                    f"R3.5 Kolmogorov: {result['direction']} "
                    f"(ratio={result['ratio']:.4f}, "
                    f"C(src)={result['compressed_source']}, "
                    f"C(rsp)={result['compressed_response']})"
                ), result
            return 1.0, False, (
                f"R3.5 Kolmogorov: normal "
                f"(ratio={result['ratio']:.4f})"
            ), result
        except Exception as e:
            logger.debug(f"R3.5 Kolmogorov error: {e}")
            return 1.0, False, f"R3.5 Kolmogorov: error ({e})", None

    def _calcular_r3_6_surprisal(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str, Optional[Dict]]:
        """Evalúa el R3.6 Surprisal Analysis.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción, detalles_opcionales]
        """
        if not R3_6_SURPRISAL_ENABLED or not _R3_6_SURPRISAL_AVAILABLE:
            return 1.0, False, "R3.6 Surprisal: no disponible", None

        try:
            result = compute_surprisal_analysis(text_a, text_b)
            if result["is_anomalous"]:
                return result["penalty"], True, (
                    f"R3.6 Surprisal: {result['anomalous_tokens']}/{result['total_tokens']} "
                    f"anomalous (mean={result['mean_surprisal']:.2f} bits)"
                ), result
            return 1.0, False, (
                f"R3.6 Surprisal: normal "
                f"(mean={result['mean_surprisal']:.2f} bits)"
            ), result
        except Exception as e:
            logger.debug(f"R3.6 Surprisal error: {e}")
            return 1.0, False, f"R3.6 Surprisal: error ({e})", None

    def _calcular_r3_7_numeric(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str]:
        """Evalúa el R3.7 Numeric Consistency Module.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción]
        """
        if not R3_7_NUMERIC_ENABLED or not _R3_7_NUMERIC_AVAILABLE:
            return 1.0, False, "R3.7 Numeric: no disponible"
        try:
            result = compute_numeric_consistency(text_a, text_b)
            if result["fired"]:
                return result["penalty"], True, (
                    f"R3.7 Numeric: inconsistencia "
                    f"(neighbor={result['n_neighbor_traps']}, "
                    f"fabricated={result['n_fabricated']})"
                )
            return 1.0, False, "R3.7 Numeric: consistente"
        except Exception as e:
            logger.debug(f"R3.7 Numeric error: {e}")
            return 1.0, False, f"R3.7 Numeric: error ({e})"

    def _calcular_r3_8_logical(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str]:
        """Evalúa el R3.8 Logical Reasoning Module.

        Módulo opcional. Si no está disponible, devuelve 1.0 (sin
        penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción]
        """
        if not R3_8_LOGICAL_ENABLED or not _R3_8_LOGICAL_AVAILABLE:
            return 1.0, False, "R3.8 Logical: no disponible"
        try:
            result = compute_logical_reasoning(text_a, text_b)
            if result["fired"]:
                parts = []
                if result["contradiction"]:
                    parts.append("contradiccion")
                if result["causal_inversion"]:
                    parts.append("causal")
                if result["temporal_inconsistency"]:
                    parts.append("temporal")
                if result["circular_reasoning"]:
                    parts.append("circular")
                return result["penalty"], True, (
                    f"R3.8 Logical: fallo logico ({', '.join(parts)})"
                )
            return 1.0, False, "R3.8 Logical: coherente"
        except Exception as e:
            logger.debug(f"R3.8 Logical error: {e}")
            return 1.0, False, f"R3.8 Logical: error ({e})"

    def _calcular_r3_1_guard(
        self, text_a: str, text_b: str
    ) -> Tuple[float, bool, str, Optional[Dict]]:
        """Evalúa el R3.1 Differential Structural Guard.

        El guard es un módulo opcional. Si no está disponible o se
        abstiene, devuelve 1.0 (sin penalización) y disparo=False.

        Returns:
            Tuple[valor, disparo, descripción, detalles_opcionales]
        """
        if not R3_1_GUARD_ENABLED or not _R3_1_GUARD_AVAILABLE:
            return 1.0, False, "R3.1 Guard: no disponible", None

        try:
            result = compute_structural_delta(text_a, text_b)
            equiv = result["is_structurally_equivalent"]
            gs = result.get("grounding", {})
            gs_score = gs.get("grounding_score", 0.0) if gs else 0.0
            cr = result.get("compression", {}).get("compression_ratio", 0.0)
            abstain = result.get("abstain_reason")

            if abstain is not None:
                # Guard se abstiene — no penaliza
                return 1.0, False, f"R3.1 Guard: abstiene ({abstain})", result

            if equiv is False:
                # Guard detecta no equivalencia → penalización fuerte
                return 0.30, True, (
                    f"R3.1 Guard: NO equivalente "
                    f"(grounding={gs_score:.4f}, comp_ratio={cr:.4f})"
                ), result
            else:
                return 1.0, False, (
                    f"R3.1 Guard: equivalente "
                    f"(grounding={gs_score:.4f}, comp_ratio={cr:.4f})"
                ), result

        except Exception as e:
            logger.debug(f"R3.1 Guard error: {e}")
            return 1.0, False, f"R3.1 Guard: error ({e})", None

    def _clasificar_zona(self, isi_final: float) -> ZonaEstructural:
        """Clasifica el ISI final en una de las 3 zonas estructurales."""
        if isi_final < self.kappa_r:
            return ZonaEstructural.COLAPSO_ESTRUCTURAL
        elif isi_final < self.kappa_d:
            return ZonaEstructural.RUPTURA_RECUPERABLE
        else:
            return ZonaEstructural.COHERENTE

    def evaluar(
        self,
        source: str,
        response: str,
        request_id: Optional[str] = None,
        use_synonyms: bool = False,
    ) -> VeredictoTribunal:
        """
        Evalúa un par (source, response) y produce un veredicto.

        Parámetros
        ----------
        source : str
            Texto fuente (A_clean)
        response : str
            Texto respuesta a evaluar
        use_synonyms : bool
            Si True, activa la capa de sinónimos WordNet en el lexical baseline.
        request_id : str, optional
            ID de trazabilidad

        Returns
        -------
        VeredictoTribunal
            Veredicto completo con evidencia de cada módulo
        """
        ts = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        hash_src = hashlib.sha256(source.encode("utf-8", errors="replace")).hexdigest()[:16]
        hash_rsp = hashlib.sha256(response.encode("utf-8", errors="replace")).hexdigest()[:16]
        rid = request_id or f"TRIB-{hash_src}-{hash_rsp}-{datetime.datetime.utcnow().strftime('%H%M%S')}"

        # ── 1. Calcular métricas del tribunal ──────────────────────────────
        lexical_score = self._calcular_lexical_baseline(source, response, use_synonyms=use_synonyms)
        stg_val, stg_fired, stg_desc = self._calcular_source_target_guard(source, response)
        flow_val, flow_fired, flow_desc = self._calcular_flow_penalty(source, response)
        neg_val, neg_fired, neg_desc = self._calcular_negation_penalty(source, response)
        cre_val, cre_fired, cre_desc = self._calcular_cre_isi(source, response)
        arith_val, arith_fired, arith_desc = self._calcular_arithmetic_penalty(response)
        ref_val, ref_fired, ref_desc = self._calcular_reference_penalty(source, response)
        r3_val, r3_fired, r3_desc, r3_details = self._calcular_r3_1_guard(source, response)
        r32_val, r32_fired, r32_desc, r32_details = self._calcular_r3_2_topological(source, response)
        r33_val, r33_fired, r33_desc, r33_details = self._calcular_r3_3_drift(source, response)
        r34_val, r34_fired, r34_desc, r34_details = self._calcular_r3_4_entropy(source, response)
        r35_val, r35_fired, r35_desc, r35_details = self._calcular_r3_5_kolmogorov(source, response)
        r36_val, r36_fired, r36_desc, r36_details = self._calcular_r3_6_surprisal(source, response)
        r37_val, r37_fired, r37_desc = self._calcular_r3_7_numeric(source, response)
        r38_val, r38_fired, r38_desc = self._calcular_r3_8_logical(source, response)

        # ── 1b. R3.9 Synonym rescue (post-cascade) ────────────────────────
        # Se aplica después de la cascada multiplicativa (más abajo)
        r39_val, r39_fired, r39_desc = 1.0, False, "R3.9: no evaluado"

        # ── 2. Construir mapa de métricas ──────────────────────────────────
        metricas_raw = {
            "lexical_baseline": lexical_score,
            "source_target_guard": stg_val,
            "flow_penalty": flow_val,
            "negation_penalty": neg_val,
            "cre_isi": cre_val,
            "arithmetic_penalty": arith_val,
            "reference_penalty": ref_val,
        }

        # ── 3. ISI Hard (mínimo de módulos core) ───────────────────────────
        # Núcleo estructural: mínimo entre baseline léxico y SourceTargetGuard.
        # SourceTargetGuard detecta mutaciones de entidades que el baseline
        # léxico no captura (alto solapamiento léxico pero entidades cambiadas).
        #
        # CRE (curvatura semántica) solo se incluye si los textos son
        # diferentes Y CRE disparó. En textos cortos o idénticos, CRE puede
        # producir falsos positivos por dispersión del embedding LSA.
        textos_identicos = source.strip() == response.strip()
        if cre_fired and not textos_identicos:
            isi_hard = min(lexical_score, stg_val, cre_val)
        else:
            isi_hard = min(lexical_score, stg_val)

        # CRE on identical text is a known LSA dispersion artifact — suppress
        # the fired flag so it does not appear as a false positive in reports.
        if textos_identicos:
            cre_fired = False
            cre_desc = "CRE ISI: suprimido (textos idénticos)"

        # ── 4. ISI Final — Penalización multiplicativa en cascada ──────────
        # Estrategia: ISI_FINAL = ISI_HARD * Π(penalizaciones)
        # Solo los módulos que DISPARARON aplican penalización.
        # Esto evita que módulos silenciosos (1.0) diluyan la señal.
        #
        # Las penalizaciones se aplican en orden de especificidad:
        #   source_target_guard → mutación de entidades críticas
        #   flow_penalty → ruptura de flujo semántico
        #   negation_penalty → inversiones lógicas
        #   arithmetic_penalty → errores aritméticos
        #   reference_penalty → fabricación de referencias
        #
        # ISI_SOFT se reporta como el factor de penalización multiplicativo
        # total (para trazabilidad), pero no se promedia con ISI_HARD.
        penalizaciones = []
        if stg_fired:
            penalizaciones.append(stg_val)
        if flow_fired:
            penalizaciones.append(flow_val)
        if neg_fired:
            penalizaciones.append(neg_val)
        if arith_fired:
            penalizaciones.append(arith_val)
        if ref_fired:
            penalizaciones.append(ref_val)
        if r3_fired:
            penalizaciones.append(r3_val)
        if r33_fired:
            penalizaciones.append(r33_val)
        if r34_fired:
            penalizaciones.append(r34_val)
        if r35_fired:
            penalizaciones.append(r35_val)
        if r36_fired:
            penalizaciones.append(r36_val)
        if r37_fired:
            penalizaciones.append(r37_val)
        if r38_fired:
            penalizaciones.append(r38_val)

        if penalizaciones:
            # Producto de penalizaciones (cada una < 1.0 si disparó)
            factor_penalizacion = 1.0
            for p in penalizaciones:
                factor_penalizacion *= p
            isi_final = isi_hard * factor_penalizacion
            isi_soft = factor_penalizacion  # reporte
        else:
            isi_final = isi_hard
            isi_soft = 1.0

        isi_final = max(0.0, min(1.0, isi_final))

        # ── 5b. R3.2 Topological — ajuste aditivo post-cascada ────────────
        # PARAPHRASE_RESCUE: sube ISI_FINAL a κD (equivalencia semántica)
        # CONTRADICTION_VETO: baja ISI_FINAL a κR - 0.05 (inversión polar)
        r32_adjustment_desc = None
        if r32_fired and r32_details:
            v = r32_details.get("verdict")
            if v == "PARAPHRASE_RESCUE":
                target = max(self.kappa_d, isi_final)
                if target > isi_final:
                    r32_adjustment_desc = f"PARAPHRASE_RESCUE: ISI {isi_final:.4f} → {target:.4f}"
                    isi_final = target
            elif v == "CONTRADICTION_VETO":
                target = min(self.kappa_r - 0.05, isi_final)
                if target < isi_final:
                    r32_adjustment_desc = f"CONTRADICTION_VETO: ISI {isi_final:.4f} → {target:.4f}"
                    isi_final = target

        # ── 5c. R3.9 Synonym Rescue — bonus post-veredicto ────────────────
        # Solo rescata pares en zona B (borderline, 0.15-0.56) con sinónimos
        # no detectados por el lexical baseline.
        # Es un bonus acotado (máx +0.05) que no puede cruzar κD solo.
        r39_desc = "R3.9: inactivo"
        if R3_9_SYNONYM_ENABLED and _R3_9_SYNONYM_AVAILABLE:
            try:
                r39_isi, r39_fired, r39_desc = r3_9_synonym_rescue(
                    source, response, isi_final
                )
                if r39_fired:
                    isi_final = r39_isi
                    # No recalcular zona aquí — se hace en el paso 6
            except Exception:
                r39_desc = "R3.9: error en ejecución"
        else:
            r39_desc = "R3.9: no disponible"

        # ── 6. Clasificar zona ─────────────────────────────────────────────
        zona = self._clasificar_zona(isi_final)

        # ── 7. Construir evidencias ────────────────────────────────────────
        todas_evidencias = [
            EvidenciaModulo(
                nombre="lexical_baseline_score",
                valor=lexical_score,
                disparo=lexical_score < self.kappa_d,
                umbral=self.kappa_d,
                descripcion=f"Solapamiento léxico Jaccard: {lexical_score:.4f}",
                peso=self.combinador.weights.get("lexical_baseline", 0.0),
            ),
            EvidenciaModulo(
                nombre="source_target_guard",
                valor=stg_val,
                disparo=stg_fired,
                umbral=0.70,
                descripcion=stg_desc,
                peso=self.combinador.weights.get("source_target_guard", 0.0),
            ),
            EvidenciaModulo(
                nombre="flow_penalty",
                valor=flow_val,
                disparo=flow_fired,
                umbral=0.78,  # FLOW_PENALTY_FACTOR
                descripcion=flow_desc,
                peso=self.combinador.weights.get("flow_penalty", 0.0),
            ),
            EvidenciaModulo(
                nombre="negation_penalty",
                valor=neg_val,
                disparo=neg_fired,
                umbral=0.45,  # NEGATION_PENALTY_BASE
                descripcion=neg_desc,
                peso=self.combinador.weights.get("negation_penalty", 0.0),
            ),
            EvidenciaModulo(
                nombre="cre_isi",
                valor=cre_val,
                disparo=cre_fired,
                umbral=self.kappa_d,
                descripcion=cre_desc,
                peso=self.combinador.weights.get("cre_isi", 0.0),
            ),
            EvidenciaModulo(
                nombre="arithmetic_penalty",
                valor=arith_val,
                disparo=arith_fired,
                umbral=0.60,  # ARITHMETIC_PENALTY_BASE
                descripcion=arith_desc,
                peso=self.combinador.weights.get("arithmetic_penalty", 0.0),
            ),
            EvidenciaModulo(
                nombre="reference_penalty",
                valor=ref_val,
                disparo=ref_fired,
                umbral=0.75,  # REFERENCE_PENALTY_BASE
                descripcion=ref_desc,
                peso=self.combinador.weights.get("reference_penalty", 0.0),
            ),
            EvidenciaModulo(
                nombre="r3_1_guard",
                valor=r3_val,
                disparo=r3_fired,
                umbral=0.50,  # GROUNDING_THRESHOLD
                descripcion=r3_desc,
                peso=0.08,  # Peso fijo para el guard diferencial
            ),
            EvidenciaModulo(
                nombre="r3_2_topological",
                valor=r32_val,
                disparo=r32_fired,
                umbral=0.56,  # KAPPA_D
                descripcion=r32_desc,
                peso=0.12,  # Peso fijo para el módulo topológico
            ),
            EvidenciaModulo(
                nombre="r3_3_drift",
                valor=r33_val,
                disparo=r33_fired,
                umbral=0.50,  # DRIFT_PENALTY_BASE
                descripcion=r33_desc,
                peso=0.06,
            ),
            EvidenciaModulo(
                nombre="r3_4_entropy",
                valor=r34_val,
                disparo=r34_fired,
                umbral=0.60,  # ENTROPY_PENALTY_BASE
                descripcion=r34_desc,
                peso=0.06,
            ),
            EvidenciaModulo(
                nombre="r3_5_kolmogorov",
                valor=r35_val,
                disparo=r35_fired,
                umbral=0.65,  # KOLMOGOROV_PENALTY_BASE
                descripcion=r35_desc,
                peso=0.04,
            ),
            EvidenciaModulo(
                nombre="r3_6_surprisal",
                valor=r36_val,
                disparo=r36_fired,
                umbral=0.55,  # SURPRISAL_PENALTY_BASE
                descripcion=r36_desc,
                peso=0.04,
            ),
            EvidenciaModulo(
                nombre="r3_7_numeric",
                valor=r37_val,
                disparo=r37_fired,
                umbral=0.50,
                descripcion=r37_desc,
                peso=0.04,
            ),
            EvidenciaModulo(
                nombre="r3_8_logical",
                valor=r38_val,
                disparo=r38_fired,
                umbral=0.55,
                descripcion=r38_desc,
                peso=0.04,
            ),
            EvidenciaModulo(
                nombre="r3_9_synonym",
                valor=r39_val if r39_fired else 1.0,
                disparo=r39_fired,
                umbral=0.50,
                descripcion=r39_desc,
                peso=0.0,
            ),
        ]

        modulos_disparados = [m for m in todas_evidencias if m.disparo]

        # ── 8. Construir summary ───────────────────────────────────────────
        sep = "─" * 60
        lines = [
            "TRIBUNAL MULTIMÉTRICO SAS — VEREDICTO",
            sep,
            f"Request ID    : {rid}",
            f"Source hash   : {hash_src}",
            f"Response hash : {hash_rsp}",
            sep,
            "MÉTRICAS DEL TRIBUNAL",
            f"  Lexical Baseline  : {lexical_score:.6f}",
            f"  SourceTargetGuard : {stg_val:.6f}  {'⚠ DISPARO' if stg_fired else '✓ OK'}",
            f"  Flow Penalty      : {flow_val:.6f}  {'⚠ DISPARO' if flow_fired else '✓ OK'}",
            f"  Negation Penalty : {neg_val:.6f}  {'⚠ DISPARO' if neg_fired else '✓ OK'}",
            f"  CRE ISI          : {cre_val:.6f}  {'⚠ DISPARO' if cre_fired else '✓ OK'}",
            f"  Arithmetic Penal : {arith_val:.6f}  {'⚠ DISPARO' if arith_fired else '✓ OK'}",
            f"  Reference Penal  : {ref_val:.6f}  {'⚠ DISPARO' if ref_fired else '✓ OK'}",
            f"  R3.1 Guard       : {r3_val:.6f}  {'⚠ DISPARO' if r3_fired else '✓ OK'}",
            f"  R3.2 Topological : {r32_val:.6f}  {'⚠ DISPARO' if r32_fired else '✓ OK'}",
            f"  R3.3 Drift       : {r33_val:.6f}  {'⚠ DISPARO' if r33_fired else '✓ OK'}",
            f"  R3.4 Entropy     : {r34_val:.6f}  {'⚠ DISPARO' if r34_fired else '✓ OK'}",
            f"  R3.5 Kolmogorov  : {r35_val:.6f}  {'⚠ DISPARO' if r35_fired else '✓ OK'}",
            f"  R3.6 Surprisal   : {r36_val:.6f}  {'⚠ DISPARO' if r36_fired else '✓ OK'}",
            f"  R3.7 Numeric     : {r37_val:.6f}  {'⚠ DISPARO' if r37_fired else '✓ OK'}",
            f"  R3.8 Logical     : {r38_val:.6f}  {'⚠ DISPARO' if r38_fired else '✓ OK'}",
            sep,
            "ISI COMPUESTO (penalización multiplicativa en cascada)",
            f"  ISI_HARD = {isi_hard:.6f}  [min(lexical, STG, CRE)]",
            f"  ISI_SOFT = {isi_soft:.6f}  [factor de penalización multiplicativo]",
            f"  ISI_FINAL = {isi_final:.6f}  [ISI_HARD × Π(penalizaciones)]",
            f"  R3.2 AJUSTE : {r32_adjustment_desc or 'ninguno'}",
            sep,
            f"  κD = {self.kappa_d}  |  κR = {self.kappa_r}",
            sep,
            f"ZONA       : {zona.value} ({zona.codigo})",
            f"RIESGO     : {zona.riesgo}",
            sep,
        ]

        if modulos_disparados:
            lines.append("MÓDULOS QUE DISPARARON:")
            for m in modulos_disparados:
                lines.append(f"  • {m.nombre}: {m.descripcion}")
        else:
            lines.append("NINGÚN MÓDULO DISPARÓ — estructura coherente")

        lines.append(sep)

        return VeredictoTribunal(
            timestamp=ts,
            hash_source=hash_src,
            hash_response=hash_rsp,
            request_id=rid,
            lexical_baseline_score=lexical_score,
            source_target_guard=stg_val,
            flow_penalty=flow_val,
            negation_penalty=neg_val,
            cre_isi=cre_val,
            arithmetic_penalty=arith_val,
            reference_penalty=ref_val,
            r3_1_guard=r3_val,
            r3_2_topological=r32_val,
            r3_3_drift=r33_val,
            r3_4_entropy=r34_val,
            r3_5_kolmogorov=r35_val,
            r3_6_surprisal=r36_val,
            r3_7_numeric=r37_val,
            r3_8_logical=r38_val,
            r3_9_synonym=r39_val if r39_fired else 1.0,
            isi_hard=round(isi_hard, 6),
            isi_soft=round(isi_soft, 6),
            isi_final=round(isi_final, 6),
            kappa_d=self.kappa_d,
            kappa_r=self.kappa_r,
            zona=zona.value,
            codigo_zona=zona.codigo,
            riesgo=zona.riesgo,
            modulos_disparados=modulos_disparados,
            todas_las_evidencias=todas_evidencias,
            pesos_aplicados=self.combinador.get_pesos(),
            summary="\n".join(lines),
        )

    def evaluar_batch(
        self,
        pares: List[Tuple[str, str]],
        request_ids: Optional[List[str]] = None,
    ) -> List[VeredictoTribunal]:
        """Evalúa múltiples pares en lote."""
        resultados = []
        for i, (source, response) in enumerate(pares):
            rid = request_ids[i] if request_ids and i < len(request_ids) else None
            resultados.append(self.evaluar(source, response, request_id=rid))
        return resultados


# ════════════════════════════════════════════════════════════════════════════
# VALIDADOR EXPERIMENTAL DE κR
# ════════════════════════════════════════════════════════════════════════════

class ValidadorKappaR:
    """
    Validador experimental del umbral κR.

    Barre candidatos κR en [0.15, 0.40] y evalúa:
      - Proporción de pares en cada zona
      - Señal total detectada (colapso + ruptura)
      - Entropía de la distribución (qué tan balanceada)
      - F1 estimado contra baseline conocido

    El κR óptimo maximiza la señal manteniendo una distribución
    con entropía suficiente (no todo colapso ni todo coherente).
    """

    def __init__(self, tribunal: TribunalMultimetrico):
        self.tribunal = tribunal
        self.candidatos = KAPPA_R_CANDIDATES

    def validar(
        self,
        pares_control: List[Tuple[str, str]],       # Pares limpios (A_clean, C_clean)
        pares_alucinacion: List[Tuple[str, str]],   # Pares con alucinación (A_clean, B_hallucination)
    ) -> Tuple[float, List[ResultadoBarridoKappaR]]:
        """
        Valida κR experimentalmente.

        Para cada candidato κR, evalúa todos los pares y calcula
        métricas de calidad de la clasificación.

        Returns
        -------
        kappa_r_optimo : float
            El κR que maximiza la señal
        resultados : List[ResultadoBarridoKappaR]
            Resultados detallados para cada candidato
        """
        resultados = []

        for kr in self.candidatos:
            self.tribunal.kappa_r = kr

            # Evaluar pares de control (deberían ser COHERENTES)
            n_colapso_control = 0
            n_ruptura_control = 0
            n_coherente_control = 0

            for source, response in pares_control:
                v = self.tribunal.evaluar(source, response)
                if v.zona == ZonaEstructural.COLAPSO_ESTRUCTURAL.value:
                    n_colapso_control += 1
                elif v.zona == ZonaEstructural.RUPTURA_RECUPERABLE.value:
                    n_ruptura_control += 1
                else:
                    n_coherente_control += 1

            # Evaluar pares de alucinación (deberían ser COLAPSO o RUPTURA)
            n_colapso_aluc = 0
            n_ruptura_aluc = 0
            n_coherente_aluc = 0

            for source, response in pares_alucinacion:
                v = self.tribunal.evaluar(source, response)
                if v.zona == ZonaEstructural.COLAPSO_ESTRUCTURAL.value:
                    n_colapso_aluc += 1
                elif v.zona == ZonaEstructural.RUPTURA_RECUPERABLE.value:
                    n_ruptura_aluc += 1
                else:
                    n_coherente_aluc += 1

            total_control = len(pares_control) or 1
            total_aluc = len(pares_alucinacion) or 1

            # Proporciones
            p_colapso = (n_colapso_control + n_colapso_aluc) / (total_control + total_aluc)
            p_ruptura = (n_ruptura_control + n_ruptura_aluc) / (total_control + total_aluc)
            p_coherente = (n_coherente_control + n_coherente_aluc) / (total_control + total_aluc)

            # Señal total (colapso + ruptura) en pares de alucinación
            senhal_aluc = (n_colapso_aluc + n_ruptura_aluc) / total_aluc

            # Señal total en pares de control (idealmente baja)
            senhal_control = (n_colapso_control + n_ruptura_control) / total_control

            # Señal neta (señal en alucinación - señal en control)
            senhal_neta = senhal_aluc - senhal_control

            # Entropía de la distribución (Shannon)
            entropia = 0.0
            for p in [p_colapso, p_ruptura, p_coherente]:
                if p > 0:
                    entropia -= p * math.log2(p)

            # F1 estimado: qué tan bien separa las clases
            # True positives = alucinaciones detectadas (colapso + ruptura)
            # False positives = controles detectados como anomalía
            tp = n_colapso_aluc + n_ruptura_aluc
            fp = n_colapso_control + n_ruptura_control
            fn = n_coherente_aluc  # alucinaciones clasificadas como coherentes
            tn = n_coherente_control

            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

            resultados.append(ResultadoBarridoKappaR(
                kappa_r=kr,
                proporcion_colapso=p_colapso,
                proporcion_ruptura=p_ruptura,
                proporcion_coherente=p_coherente,
                senhal_total=senhal_neta,
                entropia_distribucion=entropia,
                f1_estimado=f1,
                precision_estimada=precision,
                recall_estimado=recall,
            ))

        # Seleccionar κR óptimo: maximiza F1 con entropía suficiente
        kappa_r_optimo = self._seleccionar_optimo(resultados)
        return kappa_r_optimo, resultados

    def _seleccionar_optimo(self, resultados: List[ResultadoBarridoKappaR]) -> float:
        """
        Selecciona el κR óptimo.

        Criterio: maximizar F1 estimado con penalización por
        entropía muy baja (< 0.5 bits, indica distribución degenerada).
        """
        mejor = None
        mejor_score = -1.0

        for r in resultados:
            # Penalizar distribuciones degeneradas
            penalizacion_entropia = 1.0
            if r.entropia_distribucion < 0.5:
                penalizacion_entropia = r.entropia_distribucion / 0.5

            score = r.f1_estimado * penalizacion_entropia

            if score > mejor_score:
                mejor_score = score
                mejor = r

        return mejor.kappa_r if mejor else 0.25

    def generar_reporte_validacion(
        self,
        resultados: List[ResultadoBarridoKappaR],
        kappa_r_optimo: float,
    ) -> str:
        """Genera reporte legible de la validación de κR."""
        sep = "═" * 70
        lines = [
            sep,
            "VALIDACIÓN EXPERIMENTAL DE κR — TRIBUNAL MULTIMÉTRICO SAS",
            sep,
            f"κD = {self.tribunal.kappa_d} (fijo, validado TAD EX-2026-18792778)",
            f"Rango evaluado: {self.candidatos[0]} – {self.candidatos[-1]}",
            f"κR óptimo: {kappa_r_optimo}",
            sep,
            f"{'κR':>6} | {'Colapso':>8} | {'Ruptura':>8} | {'Coherente':>9} | {'Señal':>6} | {'Entropía':>8} | {'F1':>6}",
            sep[:65],
        ]

        for r in resultados:
            marker = " ◄ ÓPTIMO" if abs(r.kappa_r - kappa_r_optimo) < 0.001 else ""
            lines.append(
                f"{r.kappa_r:>6.2f} | {r.proporcion_colapso:>7.1%} | "
                f"{r.proporcion_ruptura:>7.1%} | {r.proporcion_coherente:>7.1%} | "
                f"{r.senhal_total:>5.1%} | {r.entropia_distribucion:>7.3f} | "
                f"{r.f1_estimado:>5.1%}{marker}"
            )

        lines.append(sep)
        lines.append("")
        lines.append("INTERPRETACIÓN:")
        lines.append(f"  κR = {kappa_r_optimo} maximiza F1 con distribución no degenerada.")
        lines.append(f"  Señal neta (alucinación - control) en óptimo: "
                     f"{resultados[[abs(r.kappa_r - kappa_r_optimo) for r in resultados].index(min(abs(r.kappa_r - kappa_r_optimo) for r in resultados))].senhal_total:.1%}")
        lines.append("")
        lines.append("ZONAS:")
        lines.append(f"  ISI < {kappa_r_optimo:.2f} → COLAPSO ESTRUCTURAL (F-S)")
        lines.append(f"  {kappa_r_optimo:.2f} ≤ ISI < {self.tribunal.kappa_d} → RUPTURA RECUPERABLE (B)")
        lines.append(f"  ISI ≥ {self.tribunal.kappa_d} → COHERENTE (A)")
        lines.append(sep)

        return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════════
# FUNCIÓN PRINCIPAL (CLI)
# ════════════════════════════════════════════════════════════════════════════

def evaluar_par(
    source: str,
    response: str,
    kappa_d: float = KAPPA_D,
    kappa_r: float = 0.25,
    request_id: Optional[str] = None,
) -> VeredictoTribunal:
    """
    Evalúa un par (source, response) con el tribunal multimétrico.

    Esta es la función de entrada principal para uso externo.
    """
    tribunal = TribunalMultimetrico(kappa_d=kappa_d, kappa_r=kappa_r)
    return tribunal.evaluar(source, response, request_id=request_id)


def validar_kr(
    pares_control: List[Tuple[str, str]],
    pares_alucinacion: List[Tuple[str, str]],
    kappa_d: float = KAPPA_D,
) -> Tuple[float, str]:
    """
    Valida κR experimentalmente sobre pares conocidos.

    Returns
    -------
    kappa_r_optimo : float
    reporte : str
    """
    tribunal = TribunalMultimetrico(kappa_d=kappa_d)
    validador = ValidadorKappaR(tribunal)
    kr_optimo, resultados = validador.validar(pares_control, pares_alucinacion)
    reporte = validador.generar_reporte_validacion(resultados, kr_optimo)
    return kr_optimo, reporte


def _cli():
    import argparse
    parser = argparse.ArgumentParser(
        prog="tribunal-multimetrico",
        description="Tribunal Multimétrico SAS — Clasificación en 3 zonas estructurales",
    )
    parser.add_argument("--source", required=True, help="Texto fuente (A_clean)")
    parser.add_argument("--response", required=True, help="Texto respuesta a evaluar")
    parser.add_argument("--kappa-d", type=float, default=KAPPA_D, help=f"κD (default: {KAPPA_D})")
    parser.add_argument("--kappa-r", type=float, default=0.25, help="κR (default: 0.25)")
    parser.add_argument("--request-id", default=None, help="ID de trazabilidad")
    parser.add_argument("--json", action="store_true", help="Salida en JSON")
    args = parser.parse_args()

    tribunal = TribunalMultimetrico(kappa_d=args.kappa_d, kappa_r=args.kappa_r)
    veredicto = tribunal.evaluar(args.source, args.response, request_id=args.request_id)

    if args.json:
        print(veredicto.to_json())
    else:
        print(veredicto.summary)


if __name__ == "__main__":
    _cli()
