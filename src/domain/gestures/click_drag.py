"""
click_drag.py — Gesto de clique e arraste via pinça (polegar + indicador).

Lógica:
- Polegar + indicador juntos (pinça) → mouseDown (segurar/grab)
- Enquanto em pinça + movimento → arraste (drag)
- Polegar + indicador separados → mouseUp (soltar)

Usa a posição do indicador para controle do cursor, e a distância
polegar-indicador para determinar o estado grab/release.
Histerese nos thresholds evita flutuação entre estados.
"""

import logging
from enum import Enum, auto
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, THUMB_TIP, INDEX_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class _GrabPhase(Enum):
    """Fase atual da máquina de estados do pinch-grab."""
    IDLE = auto()        # Dedos separados, cursor livre
    CONFIRMING = auto()  # Pinça detectada, aguardando confirmação (anti-flicker)
    HELD = auto()        # Mouse pressionado (arrastando)
    RELEASING = auto()   # Separação detectada, aguardando confirmação


class ClickDragGesture(BaseGesture):
    """
    Gesto de clique e arraste baseado em pinça (polegar + indicador).

    Quando o polegar e o indicador se juntam, o mouse é pressionado.
    Quando se separam, o mouse é solto. Usa histerese nos thresholds
    e confirmação por frames para evitar transições acidentais.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._phase = _GrabPhase.IDLE
        self._transition_frames = 0

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Detecta pinça polegar-indicador e gera ações de mouse.

        Usa a primeira mão detectada (mão principal).
        Retorna MOUSE_MOVE sempre, e MOUSE_DOWN/MOUSE_UP nas transições.
        """
        if not hand_states or not hand_states[0].is_valid:
            return None

        hand = hand_states[0]
        tip = hand.index_tip

        # Distância entre polegar e indicador
        pinch_dist = hand.distance_between(THUMB_TIP, INDEX_TIP)

        # Determinar se está em pinça com base nos thresholds com histerese
        is_pinching = pinch_dist < self._config.pinch_grab_activate
        is_released = pinch_dist > self._config.pinch_grab_deactivate

        # ── MÁQUINA DE ESTADOS ──
        if self._phase == _GrabPhase.IDLE:
            if is_pinching:
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _GrabPhase.HELD
                    self._transition_frames = 0
                    logger.debug(f"PinchGrab: IDLE → HELD (dist={pinch_dist:.3f})")
                    return GestureAction(
                        action_type=ActionType.MOUSE_DOWN,
                        gesture_name=self.name,
                        x=tip.x, y=tip.y,
                    )
            else:
                self._transition_frames = 0

            # Cursor livre — mover com o indicador
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=tip.x, y=tip.y,
            )

        elif self._phase == _GrabPhase.HELD:
            if is_released:
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _GrabPhase.IDLE
                    self._transition_frames = 0
                    logger.debug(f"PinchGrab: HELD → IDLE (dist={pinch_dist:.3f})")
                    return GestureAction(
                        action_type=ActionType.MOUSE_UP,
                        gesture_name=self.name,
                        x=tip.x, y=tip.y,
                    )
            else:
                self._transition_frames = 0

            # Arrastando — mover com o indicador
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=tip.x, y=tip.y,
            )

        return None

    @property
    def name(self) -> str:
        return "Pinch Grab"

    @property
    def priority(self) -> int:
        return 10

    def reset(self):
        self._phase = _GrabPhase.IDLE
        self._transition_frames = 0

    @property
    def current_phase(self) -> str:
        """Retorna a fase atual (para debug/overlay)."""
        return self._phase.name
