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
    Gesto Bimanual para Mudar de Janela (Alt+Tab).
    - Quick Switch: Mão Base fazendo 'Sinal da Paz' (V), e Mão Ativa faz "Swipe". Manda [Alt+Tab] imediato.
    - Carousel Mode: Mão Base fica "Aberta" na tela. Isso RETÉM a tecla ALT. Mão Ativa dá um tap pro lado,
      enviando apenas "Tab". Puxar a Mão Base pra trás (fechar/sumir) solta a tecla ALT e finaliza o menu!
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._anchor_x: Optional[tuple[float, float]] = None
        self._last_trigger_time: float = 0.0
        self._carousel_active: bool = False

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        # Se perdeu mãos: SOLTA O MENU se estava aberto
        if len(hand_states) < 2 or not hand_states[0].is_valid or not hand_states[1].is_valid:
            if self._carousel_active:
                self.reset()
                logger.info("👋 Soltou Menu Alt+Tab (Carousel Oculto)")
                return GestureAction(action_type=ActionType.CAROUSEL_RELEASE, gesture_name=self.name)
            self.reset()
            return None

        now = time.time()
        h1, h2 = hand_states[0], hand_states[1]

        # Validando cenários de Mão Base vs Mão Ativa
        base_h, active_h = None, None
        is_quick = False

        if h1.is_open and h2.is_open:
            # Para 2 mãos abertas, o Carousel se engatilha, mas qual é a base? A que se mexe menos.
            # Iremos avaliar os deltas em breve. Por hora, assumimos cenário genérico.
            pass
        elif h1.is_peace and h2.is_open:
            base_h, active_h = h1, h2
            is_quick = True
        elif h2.is_peace and h1.is_open:
            base_h, active_h = h2, h1
            is_quick = True

        if not (h1.is_open and h2.is_open) and not is_quick:
            # Qualquer quebra de formação desliga o carrossel visível
            if self._carousel_active:
                self.reset()
                logger.info("👋 Soltou Menu Alt+Tab (Quebra de Posição)")
                return GestureAction(action_type=ActionType.CAROUSEL_RELEASE, gesture_name=self.name)
            self.reset()
            return None

        # -- Ativação do Carrossel Segurado (se ambas estiverem is_open e for o primeiro frame) --
        if not is_quick and not self._carousel_active:
            self._carousel_active = True
            self._anchor_x = (h1.palm_center.x, h2.palm_center.x)
            logger.info("⏳ Carousel Armado! (Segurando ALT...)")
            return GestureAction(action_type=ActionType.CAROUSEL_HOLD, gesture_name=self.name)

        # Continua... Se está em pulso muito rápido por causa do Cooldown, ignora avaliação de Swipe
        if now - self._last_trigger_time < self._config.switch_window_cooldown:
            return None

        # -- Análise do Swipe (Delta X) --
        x1 = h1.palm_center.x
        x2 = h2.palm_center.x

        if self._anchor_x is None:
            self._anchor_x = (x1, x2)
            return None

        ax1, ax2 = self._anchor_x

        delta1 = x1 - ax1
        delta2 = x2 - ax2

        hand1_threshold = self._config.switch_window_deadzone * h1.palm_scale
        hand2_threshold = self._config.switch_window_deadzone * h2.palm_scale

        active_hand_delta = 0.0
        
        # Decide quem foi a mão varredora se nenhuma for obrigatória (is_quick já setou hand ativa, mas vamos confirmar por deslize)
        if abs(delta1) > hand1_threshold and abs(delta2) < hand2_threshold:
            active_hand_delta = delta1
        elif abs(delta2) > hand2_threshold and abs(delta1) < hand1_threshold:
            active_hand_delta = delta2
        
        if active_hand_delta != 0.0:
            self._last_trigger_time = now
            self._anchor_x = (x1, x2) # Renova âncora após um Tapa
            
            is_next = active_hand_delta > 0 # Pra direita

            if is_quick:
                # Mode 1: Quick Bat-volta ("A Paz Tab")
                log_icon = "👉" if is_next else "👈"
                logger.info(f"{log_icon} Quick Switch ({'Next' if is_next else 'Prev'})")
                return GestureAction(
                    action_type=ActionType.SWITCH_WINDOW_NEXT if is_next else ActionType.SWITCH_WINDOW_PREV,
                    gesture_name=self.name
                )
            else:
                # Mode 2: Carousel Menu Shift ("Tabzinho") dentro do Alt previamente segurado
                logger.info(f"🔄 Carousel Scroll ({'Right' if is_next else 'Left'})")
                return GestureAction(
                    action_type=ActionType.CAROUSEL_TAB if is_next else ActionType.CAROUSEL_SHIFT_TAB,
                    gesture_name=self.name
                )
        
        return None

    @property
    def name(self) -> str:
        return "Swipe Window (Alt+Tab Manager)"

    @property
    def priority(self) -> int:
        return 30

    def reset(self):
        self._anchor_x = None
        self._carousel_active = False
