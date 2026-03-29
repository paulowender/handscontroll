"""
switch_window.py — Gesto Bimanual para Mudar de Janela (Alt+Tab).

Detecta quando uma mão está aberta ("segurando / base") 
e a outra varre horizontalmente (Swipe Left / Right).
"""
import logging
import time
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class SwitchWindowGesture(BaseGesture):
    """
    Gesto de Alternar Janelas via Hand Swipe Bimanual.
    Para prevenir esbarrões acidentais, exibe-se 2 mãos. 
    A Mão Base fica parada (AbsDelta < deadzone) 
    A Mão Ativa movimenta na Horizontal para os lados e estoura o limite.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._anchor_x: Optional[tuple[float, float]] = None
        self._last_trigger_time: float = 0.0

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        if len(hand_states) < 2 or not hand_states[0].is_valid or not hand_states[1].is_valid:
            self.reset()
            return None

        # Cooldown para evitar que o Windows lance 50 Alt+Tabs em uma única puxada devagar
        now = time.time()
        if now - self._last_trigger_time < self._config.switch_window_cooldown:
            return None
        
        h1, h2 = hand_states[0], hand_states[1]

        # Ambas mãos precisam estar abertas (uma de base segurando chave imaginária)
        if h1.is_open and h2.is_open:
            x1 = h1.palm_center.x
            x2 = h2.palm_center.x

            if self._anchor_x is None:
                # Guardamos a Posição X1 e X2 simultaneamente para identificar quem vai viajar no futuro
                self._anchor_x = (x1, x2)
                return None

            ax1, ax2 = self._anchor_x

            delta1 = x1 - ax1
            delta2 = x2 - ax2

            # Analisar quem estourou o limite X primeiro (Swipe Deadzone adaptado ao tamanho da palma para scale-invariance)
            hand1_threshold = self._config.switch_window_deadzone * h1.palm_scale
            hand2_threshold = self._config.switch_window_deadzone * h2.palm_scale

            active_hand_delta = 0.0
            
            # Avalia Cenário: se atirou delta X cruzando limite, e a outra mão não superou o seu próprio limite (ficou na base)
            if abs(delta1) > hand1_threshold and abs(delta2) < hand2_threshold:
                active_hand_delta = delta1  # Hand 1 = Ativa, Hand 2 = Base
            elif abs(delta2) > hand2_threshold and abs(delta1) < hand1_threshold:
                active_hand_delta = delta2  # Hand 2 = Ativa, Hand 1 = Base
            
            if active_hand_delta != 0.0:
                self._last_trigger_time = now
                # Resetar as âncoras forçadamente permite recomeçar avaliação do zero no próximo frame útil
                self._anchor_x = (x1, x2)
                
                # Considerando a imagem espelhada, Deltas Positivos implicam que a mão "deslizou" da esquerda apontando à direita:
                if active_hand_delta > 0:
                    logger.info(f"👉 Hand Swipe pra Direita (Alt+Tab/Next Window)")
                    return GestureAction(
                        action_type=ActionType.SWITCH_WINDOW_NEXT,
                        gesture_name=self.name
                    )
                else:
                    logger.info(f"👈 Hand Swipe pra Esquerda (Alt+Shift+Tab/Prev Window)")
                    return GestureAction(
                        action_type=ActionType.SWITCH_WINDOW_PREV,
                        gesture_name=self.name
                    )
            
            # Se não alcançou atirar, apenas manter avaliação (None).
            return None
        else:
            # Qualquer mão fechar, reseta o gesto inteiro
            self.reset()
            return None

    @property
    def name(self) -> str:
        return "Swipe Window (Alt+Tab/Prev)"

    @property
    def priority(self) -> int:
        return 30

    def reset(self):
        self._anchor_x = None
