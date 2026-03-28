"""
pinch_zoom.py — Gesto de zoom com duas mãos abertas.

Detecta duas mãos com palmas abertas voltadas para a câmera e
converte a variação de distância entre elas em scroll (zoom).

Lógica:
1. Requer exatamente 2 mãos detectadas, ambas com dedos abertos
2. Calcula a distância entre os centros das palmas
3. Delta de distância entre frames → scroll proporcional:
   - Afastar mãos = zoom in (scroll up)
   - Aproximar mãos = zoom out (scroll down)
4. Velocidade proporcional: pouco afastamento = zoom suave,
   muito afastamento = zoom rápido
5. Quando uma mão sai ou fecha, o zoom para imediatamente
"""

import logging
import math
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class PinchZoomGesture(BaseGesture):
    """
    Gesto de zoom usando duas mãos abertas.

    Ativa apenas quando ambas as mãos estão com palma aberta
    (mínimo de dedos estendidos configurável). A distância entre
    as palmas controla a intensidade e direção do zoom.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._active = False
        # Distância de referência quando o zoom foi ativado (baseline)
        self._baseline_distance: Optional[float] = None
        # Distância do frame anterior para cálculo de delta
        self._prev_distance: Optional[float] = None

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Detecta zoom com duas mãos e calcula scroll proporcional.

        Requer exatamente 2 mãos válidas com palmas abertas.
        Retorna SCROLL com intensidade proporcional ao delta de distância.
        """
        # ── Verificar pré-condições: 2 mãos válidas e abertas ──
        if len(hand_states) < 2:
            self._deactivate("menos de 2 mãos")
            return None

        hand_a = hand_states[0]
        hand_b = hand_states[1]

        if not hand_a.is_valid or not hand_b.is_valid:
            self._deactivate("mão inválida")
            return None

        # Verificar se ambas as mãos têm dedos suficientes estendidos
        # (palma aberta voltada para a câmera)
        fingers_a = sum(hand_a.fingers_extended)
        fingers_b = sum(hand_b.fingers_extended)
        min_fingers = self._config.zoom_min_fingers_open

        if fingers_a < min_fingers or fingers_b < min_fingers:
            self._deactivate(f"dedos insuficientes ({fingers_a}, {fingers_b})")
            return None

        # ── Calcular distância entre as palmas ──
        palm_a = hand_a.palm_center
        palm_b = hand_b.palm_center
        current_distance = math.sqrt(
            (palm_a.x - palm_b.x) ** 2 +
            (palm_a.y - palm_b.y) ** 2
        )

        # ── Ativação ──
        if not self._active:
            # Só ativar se as mãos estão a uma distância mínima
            if current_distance >= self._config.zoom_min_palm_distance:
                self._active = True
                self._baseline_distance = current_distance
                self._prev_distance = current_distance
                logger.debug(
                    f"TwoHandZoom ATIVADO (dist={current_distance:.3f})"
                )
            return None

        # ── Calcular delta de distância (proporcional) ──
        if self._prev_distance is None:
            self._prev_distance = current_distance
            return None

        delta = current_distance - self._prev_distance
        self._prev_distance = current_distance

        # Converter delta em scroll com sensibilidade proporcional:
        # delta grande → scroll rápido, delta pequeno → scroll suave
        raw_scroll = delta * self._config.zoom_sensitivity

        # Clampar para evitar saltos bruscos
        max_scroll = self._config.zoom_max_scroll_per_frame
        scroll_amount = int(max(-max_scroll, min(max_scroll, raw_scroll)))

        # Ignorar micro-variações (anti-ruído)
        if abs(scroll_amount) == 0:
            return None

        return GestureAction(
            action_type=ActionType.SCROLL,
            gesture_name=self.name,
            scroll_amount=scroll_amount,
        )

    def _deactivate(self, reason: str = ""):
        """Desativa o zoom e reseta o estado."""
        if self._active:
            logger.debug(f"TwoHandZoom DESATIVADO ({reason})")
        self._active = False
        self._baseline_distance = None
        self._prev_distance = None

    @property
    def name(self) -> str:
        return "Two-Hand Zoom"

    @property
    def priority(self) -> int:
        # Prioridade alta — quando 2 mãos abertas estão presentes,
        # o zoom tem preferência sobre click/drag
        return 20

    def reset(self):
        self._deactivate("reset")

    @property
    def is_active(self) -> bool:
        return self._active
