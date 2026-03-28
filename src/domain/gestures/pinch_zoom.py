"""
pinch_zoom.py — Gesto de pinça para zoom (scroll).

Detecta quando o polegar e o indicador se aproximam (pinça ativa)
e converte o delta de distância entre frames em scroll vertical,
simulando o gesto natural de zoom com dois dedos.

Lógica:
1. Distância polegar↔indicador < threshold → pinça ativa
2. Delta de distância vs frame anterior → scroll up/down
3. Distância > threshold → pinça desativa
"""

import logging
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, THUMB_TIP, INDEX_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class PinchZoomGesture(BaseGesture):
    """
    Gesto de pinça para controle de zoom via scroll.

    Usa histerese nos limiares de ativação/desativação para
    evitar oscilação quando a distância está próxima do threshold.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._active = False
        self._prev_distance: Optional[float] = None

    def detect(self, hand_state: HandState) -> Optional[GestureAction]:
        """
        Detecta o gesto de pinça e calcula o scroll correspondente.

        Returns:
            GestureAction com SCROLL se a pinça está ativa e houve
            variação de distância significativa, None caso contrário.
        """
        if not hand_state.is_valid:
            return None

        # Calcular distância entre polegar e indicador
        distance = hand_state.distance_between(THUMB_TIP, INDEX_TIP)

        # ── Ativação/Desativação com histerese ──
        if not self._active:
            if distance < self._config.pinch_activate_distance:
                self._active = True
                self._prev_distance = distance
                logger.debug(f"Pinch ativado (dist={distance:.3f})")
                return None  # Não gerar scroll no frame de ativação
        else:
            if distance > self._config.pinch_deactivate_distance:
                self._active = False
                self._prev_distance = None
                logger.debug(f"Pinch desativado (dist={distance:.3f})")
                return None

        if not self._active:
            return None

        # ── Calcular delta de distância ──
        if self._prev_distance is not None:
            delta = distance - self._prev_distance

            # Converter delta em quantidade de scroll
            scroll_amount = int(delta * self._config.pinch_scroll_sensitivity)

            self._prev_distance = distance

            if abs(scroll_amount) > 0:
                return GestureAction(
                    action_type=ActionType.SCROLL,
                    gesture_name=self.name,
                    scroll_amount=scroll_amount,
                )

        self._prev_distance = distance
        return None

    @property
    def name(self) -> str:
        return "Pinch/Zoom"

    @property
    def priority(self) -> int:
        # Prioridade alta — sobrescreve click/drag quando pinça está ativa
        return 20

    def reset(self):
        """Reseta o estado da pinça."""
        self._active = False
        self._prev_distance = None

    @property
    def is_active(self) -> bool:
        """Retorna se a pinça está ativa (para debug/overlay)."""
        return self._active
