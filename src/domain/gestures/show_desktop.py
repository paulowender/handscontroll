"""
show_desktop.py — Gesto Bimanual para Mostrar Área de Trabalho (Win + D).

Detecta quando duas mãos abertas (is_open) descem juntas rapidamente.
"""
import logging
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class ShowDesktopGesture(BaseGesture):
    """
    Gesto de mostrar Área de Trabalho.
    Exige 2 mãos identificadas na tela, ambas abertas, que devem afundar (cruzando o eixo Y para baixo).
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._anchor_y1: Optional[float] = None
        self._anchor_y2: Optional[float] = None

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        if len(hand_states) < 2 or not hand_states[0].is_valid or not hand_states[1].is_valid:
            self.reset()
            return None

        h1, h2 = hand_states[0], hand_states[1]

        if h1.is_open and h2.is_open:
            y1 = h1.palm_center.y
            y2 = h2.palm_center.y

            if self._anchor_y1 is None or self._anchor_y2 is None:
                self._anchor_y1 = y1
                self._anchor_y2 = y2
                return None

            # Subir a mão atualiza a âncora para o topo (pull-to-refresh style)
            if y1 < self._anchor_y1:
                self._anchor_y1 = y1
            if y2 < self._anchor_y2:
                self._anchor_y2 = y2

            delta1 = y1 - self._anchor_y1
            delta2 = y2 - self._anchor_y2

            deadzone = self._config.show_desktop_deadzone

            # Ambas as mãos descendo cruzaram o limite juntas
            if delta1 > deadzone and delta2 > deadzone:
                logger.info(f"👉 Show Desktop detectado! Deltas: {delta1:.2f}, {delta2:.2f}")
                self.reset() # Obriga as mãos a saírem do gesto (ou subirem) para rearmar
                return GestureAction(
                    action_type=ActionType.SHOW_DESKTOP,
                    gesture_name=self.name
                )
        else:
            self.reset()

        return None

    @property
    def name(self) -> str:
        return "Show Desktop (Drop Hands)"

    @property
    def priority(self) -> int:
        return 30  # Altíssima prioridade, rouba o evento e previne cliques

    def reset(self):
        self._anchor_y1 = None
        self._anchor_y2 = None
