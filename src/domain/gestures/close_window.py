"""
close_window.py — Gesto Bimanual para Fechar Janela (Alt+F4).

Mão Base: Aberta (is_open) aguardando o comando.
Mão Ativa: Punho Fechado (is_fist) dá uma "Martelada" caindo rapidamente pelo eixo Y.
"""
import logging
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class CloseWindowGesture(BaseGesture):
    """
    Simula Alt+F4 ("Hammer Smash").
    Exige Coordenação Assimétrica: Uma mão espalmada parada + Outro braço batendo como um martelo.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._anchor_y: Optional[float] = None

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        if len(hand_states) < 2 or not hand_states[0].is_valid or not hand_states[1].is_valid:
            self.reset()
            return None

        h1, h2 = hand_states[0], hand_states[1]

        active_hand = None
        base_hand = None

        # Avaliar assimetria: quem é a Bandeja e quem é o Martelo
        if h1.is_open and h2.is_fist:
            base_hand, active_hand = h1, h2
        elif h2.is_open and h1.is_fist:
            base_hand, active_hand = h2, h1

        if active_hand and base_hand:
            y_hammer = active_hand.palm_center.y

            if self._anchor_y is None:
                self._anchor_y = y_hammer
                return None

            # Pull-to-refresh: se o punho estiver sendo erguido no ar para preparar a batida, 
            # a âncora sobe junto acompanhando a altura máxima
            if y_hammer < self._anchor_y:
                self._anchor_y = y_hammer

            delta = y_hammer - self._anchor_y

            deadzone = self._config.close_window_deadzone

            if delta > deadzone:
                logger.info(f"🔨 Hammer Smash! Fechando Janela (Alt+F4) | Delta: {delta:.2f}")
                self.reset()
                return GestureAction(
                    action_type=ActionType.CLOSE_WINDOW,
                    gesture_name=self.name
                )
        else:
            self.reset()

        return None

    @property
    def name(self) -> str:
        return "Close Window (Hammer Smash)"

    @property
    def priority(self) -> int:
        return 35  # Máxima prioridade possível

    def reset(self):
        self._anchor_y = None
