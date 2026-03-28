"""
volume_rotate.py — Gesto de rotação para controle de volume.

Detecta a rotação angular entre polegar e indicador e converte
o delta angular entre frames em ajuste de volume do sistema.

Lógica:
1. Calcular ângulo atan2 entre polegar e indicador
2. Delta angular vs frame anterior > threshold → ajuste de volume
3. Delta positivo = volume up, negativo = volume down
"""

import logging
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, THUMB_TIP, INDEX_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class VolumeRotateGesture(BaseGesture):
    """
    Gesto de rotação para ajuste de volume.

    Ativo apenas quando exatamente 2 dedos estão estendidos
    (polegar + indicador), evitando conflito com outros gestos.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._prev_angle: Optional[float] = None
        self._active = False

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Detecta rotação do polegar-indicador e gera ação de volume.

        O gesto é ativado quando exatamente polegar + indicador
        estão estendidos (pose de "arma/L"). Usa a primeira mão.
        """
        if not hand_states or not hand_states[0].is_valid:
            return None

        hand_state = hand_states[0]
        fingers = hand_state.fingers_extended

        # Ativar apenas quando polegar + indicador estendidos, outros fechados
        thumb_extended = fingers[0]
        index_extended = fingers[1]
        others_closed = not any(fingers[2:])

        if thumb_extended and index_extended and others_closed:
            self._active = True
        else:
            if self._active:
                self._active = False
                self._prev_angle = None
            return None

        # Calcular ângulo atual entre polegar e indicador
        current_angle = hand_state.rotation_angle_thumb_index()

        if self._prev_angle is None:
            self._prev_angle = current_angle
            return None

        # Calcular delta angular, tratando wrap-around (-180 ↔ 180)
        delta = current_angle - self._prev_angle

        # Normalizar delta para o intervalo [-180, 180]
        if delta > 180:
            delta -= 360
        elif delta < -180:
            delta += 360

        self._prev_angle = current_angle

        # Aplicar threshold para evitar ruído
        if abs(delta) < self._config.volume_angle_threshold:
            return None

        # Determinar direção do ajuste
        if delta > 0:
            logger.debug(f"Volume Up (delta={delta:.1f}°)")
            return GestureAction(
                action_type=ActionType.VOLUME_UP,
                gesture_name=self.name,
            )
        else:
            logger.debug(f"Volume Down (delta={delta:.1f}°)")
            return GestureAction(
                action_type=ActionType.VOLUME_DOWN,
                gesture_name=self.name,
            )

    @property
    def name(self) -> str:
        return "Volume/Rotate"

    @property
    def priority(self) -> int:
        # Prioridade intermediária
        return 15

    def reset(self):
        """Reseta o estado da rotação."""
        self._prev_angle = None
        self._active = False
