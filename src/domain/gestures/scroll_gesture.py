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
        self._prev_y: Optional[float] = None

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        if not hand_states or not hand_states[0].is_valid:
            self._prev_y = None
            return None

        hand = hand_states[0]
        ext = hand.fingers_extended
        
        # Ativa quando indicador e médio estiverem estendidos e anelar/mínimo dobrados.
        # Ignoramos o estado do polegar (ext[0]), pois a detecção dele costuma
        # falhar (detectar como aberto) quando fechamos a mão lateralmente.
        # [1]=indicador, [2]=médio, [3]=anelar, [4]=mínimo
        if ext[1] and ext[2] and not ext[3] and not ext[4]:
            # Posição média vertical dos dois dedos
            avg_y = (hand.landmarks[INDEX_TIP]["y"] + hand.landmarks[MIDDLE_TIP]["y"]) / 2.0

            if self._prev_y is None:
                self._prev_y = avg_y
                # Retorna NONE para inicializar, em vez de voltar pro MOUSE_MOVE normal
                return GestureAction(action_type=ActionType.NONE, gesture_name=self.name)

            delta_y = avg_y - self._prev_y
            
            # Se a mão moveu o suficiente (deadzone anti-jitter)
            if abs(delta_y) > self._config.scroll_deadzone:
                # O pynput scroll(dx, dy) recebe dy positivo para rolar para *cima*.
                # Multiplicamos por uma sensibilidade MAIOR para garantir que funcione em browsers.
                # Aumentando para 150 para ter uma rolagem mais fluida (antes 80.0).
                scroll_amount = int(-(delta_y * 150.0))
                
                # Só despachar se tiver arredondado pra um inteiro não-zero
                if scroll_amount != 0:
                    self._prev_y = avg_y
                    logger.debug(f"Scroll delta Y={delta_y:.3f} -> amount={scroll_amount}")
                    return GestureAction(
                        action_type=ActionType.SCROLL,
                        gesture_name=self.name,
                        scroll_amount=scroll_amount
                    )
            
            # Continua ativo, e bloqueia outros movimentos absorvendo com NONE
            return GestureAction(action_type=ActionType.NONE, gesture_name=self.name)
            
        else:
            self._prev_y = None
            
        return None

    @property
    def name(self) -> str:
        return "2-Finger Scroll"

    @property
    def priority(self) -> int:
        return 15  # Maior que click/drag para bloquear movimento enquanto rola

    def reset(self):
        self._prev_y = None
