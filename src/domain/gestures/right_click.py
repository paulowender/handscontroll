"""
right_click.py — Gesto de clique com botão direito.

Lógica: Pinça rápida (polagar + dedo médio) dispara um MOUSE_RIGHT_CLICK.
A mecânica é similar ao clique esquerdo, mas usa um dedo diferente e 
só emite a ação na soltura da pinça (TAP), evitando arrastar com o botão direito.
"""

import logging
from enum import Enum, auto
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, THUMB_TIP, MIDDLE_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class _Phase(Enum):
    IDLE = auto()
    PINCHING = auto()


class RightClickGesture(BaseGesture):
    """
    Gesto de clique direito via pinça envolvendo polegar + dedo médio.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._phase = _Phase.IDLE
        self._transition_frames = 0

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        if not hand_states or not hand_states[0].is_valid:
            return None

        hand = hand_states[0]
        pinch_dist = hand.scaled_distance_between(THUMB_TIP, MIDDLE_TIP)

        is_pinching = pinch_dist < self._config.right_click_activate
        is_released = pinch_dist > self._config.right_click_deactivate

        if self._phase == _Phase.IDLE:
            if is_pinching:
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _Phase.PINCHING
                    self._transition_frames = 0
            else:
                self._transition_frames = 0

        elif self._phase == _Phase.PINCHING:
            if is_released:
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _Phase.IDLE
                    self._transition_frames = 0
                    logger.debug("Right Click detectado!")
                    # Retorna um trigger pontual de clique com botão direito.
                    # As coordenadas x,y são ignoradas no HID Controller porque
                    # o cursor já está naquela posição.
                    return GestureAction(
                        action_type=ActionType.MOUSE_RIGHT_CLICK,
                        gesture_name=self.name
                    )
            else:
                self._transition_frames = 0

        return None

    @property
    def name(self) -> str:
        return "Right Click"

    @property
    def priority(self) -> int:
        return 12  # Ligeiramente superior ao click/drag padrão

    def reset(self):
        self._phase = _Phase.IDLE
        self._transition_frames = 0
