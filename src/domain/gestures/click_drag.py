"""
click_drag.py — Gesto de clique e arraste (mão aberta/fechada).

Lógica:
- Mão aberta → fechada: mouseDown (inicia clique/arraste)
- Mão fechada + movimento: arraste (drag)
- Mão fechada → aberta: mouseUp (finaliza clique/arraste)

Usa histerese (state_change_frames) para evitar transições acidentais
causadas por detecção instável entre frames.
"""

import logging
from enum import Enum, auto
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class _HandPhase(Enum):
    """Fase atual da máquina de estados do gesto."""
    IDLE = auto()       # Mão aberta, sem ação
    PRESSING = auto()   # Transição para fechada (aguardando confirmação)
    HELD = auto()       # Mouse pressionado (arrastando)
    RELEASING = auto()  # Transição para aberta (aguardando confirmação)


class ClickDragGesture(BaseGesture):
    """
    Gesto de clique e arraste baseado em mão aberta/fechada.

    Implementa uma máquina de estados com histerese para
    transições confiáveis entre os estados IDLE e HELD.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._phase = _HandPhase.IDLE
        # Contador de frames no estado de transição (histerese)
        self._transition_frames = 0
        # Threshold de frames necessários para confirmar transição
        self._required_frames = config.state_change_frames

    def detect(self, hand_state: HandState) -> Optional[GestureAction]:
        """
        Detecta transições mão aberta ↔ fechada e gera ações de mouse.

        A máquina de estados garante que transições rápidas/instáveis
        não causem clicks acidentais.
        """
        if not hand_state.is_valid:
            return None

        is_closed = hand_state.is_closed
        is_open = hand_state.is_open

        # Coordenadas do indicador para movimento do cursor
        tip = hand_state.index_tip

        # ── MÁQUINA DE ESTADOS ──
        if self._phase == _HandPhase.IDLE:
            if is_closed:
                # Iniciar transição: mão fechando
                self._transition_frames += 1
                if self._transition_frames >= self._required_frames:
                    # Confirmada a transição → mouseDown
                    self._phase = _HandPhase.HELD
                    self._transition_frames = 0
                    logger.debug("Gesto ClickDrag: IDLE → HELD (mouseDown)")
                    return GestureAction(
                        action_type=ActionType.MOUSE_DOWN,
                        gesture_name=self.name,
                        x=tip.x,
                        y=tip.y,
                    )
            else:
                self._transition_frames = 0

            # Enquanto em IDLE, mover cursor normalmente
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=tip.x,
                y=tip.y,
            )

        elif self._phase == _HandPhase.HELD:
            if is_open:
                # Iniciar transição: mão abrindo
                self._transition_frames += 1
                if self._transition_frames >= self._required_frames:
                    # Confirmada a transição → mouseUp
                    self._phase = _HandPhase.IDLE
                    self._transition_frames = 0
                    logger.debug("Gesto ClickDrag: HELD → IDLE (mouseUp)")
                    return GestureAction(
                        action_type=ActionType.MOUSE_UP,
                        gesture_name=self.name,
                        x=tip.x,
                        y=tip.y,
                    )
            else:
                self._transition_frames = 0

            # Enquanto HELD, mover cursor (arrastando)
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=tip.x,
                y=tip.y,
            )

        return None

    @property
    def name(self) -> str:
        return "Click/Drag"

    @property
    def priority(self) -> int:
        # Prioridade base — outros gestos mais específicos podem sobrescrevê-lo
        return 10

    def reset(self):
        """Reseta a máquina de estados."""
        self._phase = _HandPhase.IDLE
        self._transition_frames = 0

    @property
    def current_phase(self) -> str:
        """Retorna a fase atual (para debug/overlay)."""
        return self._phase.name
