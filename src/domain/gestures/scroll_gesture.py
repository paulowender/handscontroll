"""
scroll_gesture.py — Gesto de rolagem (scroll) com uma mão.

Detecta quando apenas os dedos indicador e médio estão estendidos (sinal da paz/2 dedos)
e converte o movimento vertical (eixo Y) em scroll da tela.

Lógica:
1. Requer que os dedos [indicador, médio] estejam estendidos e os outros dobrados.
2. Calcula a posição Y média desses dois dedos.
3. Delta Y entre frames → scroll proporcional:
   - Mão descendo (Y aumenta) = scroll down (scroll nativo inverte o sinal)
   - Mão subindo (Y diminui) = scroll up
"""
import logging
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, INDEX_TIP, MIDDLE_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class ScrollGesture(BaseGesture):
    """
    Gesto de rolagem usando os dedos indicador e médio da uma mão.
    Assemelha-se ao scroll de dois dedos de um touchpad.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._anchor_y: Optional[float] = None
        self._scroll_accumulator: float = 0.0

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        if not hand_states or not hand_states[0].is_valid:
            self._anchor_y = None
            self._scroll_accumulator = 0.0
            return None

        hand = hand_states[0]
        ext = hand.fingers_extended
        
        # Ativa quando indicador e médio estiverem estendidos e anelar/mínimo dobrados.
        if ext[1] and ext[2] and not ext[3] and not ext[4]:
            avg_y = (hand.landmarks[INDEX_TIP]["y"] + hand.landmarks[MIDDLE_TIP]["y"]) / 2.0

            if self._anchor_y is None:
                self._anchor_y = avg_y
                self._scroll_accumulator = 0.0
                return GestureAction(action_type=ActionType.NONE, gesture_name=self.name)

            offset = avg_y - self._anchor_y
            
            # Deadzone adaptativo ao tamanho da mão (~10% da palma)
            deadzone = 0.10 * hand.palm_scale
            
            if abs(offset) > deadzone:
                # Remove a deadzone do cálculo para começar do zero de velocidade
                active_offset = offset - deadzone if offset > 0 else offset + deadzone
                
                # A velocidade é proporcional ao deslocamento ativo. 
                # (15.0 é um fator empírico testado de conversão offset->ticks por frame)
                speed = active_offset * 15.0
                
                self._scroll_accumulator += speed
                scroll_amount = int(self._scroll_accumulator)
                
                if scroll_amount != 0:
                    self._scroll_accumulator -= scroll_amount
                    # Mão desce (Y positivo) -> scroll_amount positivo -> rola PARA BAIXO (pynput inverte, então passamos negativo)
                    logger.debug(f"Joystick Scroll offset={active_offset:.3f} -> amount={-scroll_amount}")
                    return GestureAction(
                        action_type=ActionType.SCROLL,
                        gesture_name=self.name,
                        scroll_amount=-scroll_amount
                    )
            
            # Bloqueia movimento de cursor enquanto os 2 dedos estão levantados
            return GestureAction(action_type=ActionType.NONE, gesture_name=self.name)
            
        else:
            self._anchor_y = None
            self._scroll_accumulator = 0.0
            
        return None

    @property
    def name(self) -> str:
        return "2-Finger Scroll"

    @property
    def priority(self) -> int:
        return 15  # Maior que click/drag para bloquear movimento enquanto rola

    def reset(self):
        self._prev_y = None
