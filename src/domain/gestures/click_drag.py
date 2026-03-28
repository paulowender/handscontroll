"""
click_drag.py — Gesto unificado de clique, duplo clique e arraste via pinça.

Distingue a intenção do usuário pela duração e frequência da pinça:

  ┌─────────────────────────────────────────────────────────┐
  │  Pinça rápida (<300ms)        → Clique simples          │
  │  Duas pinças rápidas (<500ms) → Duplo clique            │
  │  Pinça segurada (>300ms)      → Drag (mouseDown+move)   │
  └─────────────────────────────────────────────────────────┘

A lógica usa uma máquina de estados com timers para diferenciar
os três comportamentos usando o mesmo gesto físico.
"""

import logging
import time
from enum import Enum, auto
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, THUMB_TIP, INDEX_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)

# Constantes de timing (em segundos)
TAP_MAX_DURATION = 0.30       # Pinça < 300ms = tap (não drag)
DOUBLE_TAP_WINDOW = 0.50      # Intervalo máximo entre dois taps para duplo clique
DRAG_MIN_DURATION = 0.30      # Pinça > 300ms = inicia drag


class _Phase(Enum):
    """Fase da máquina de estados."""
    IDLE = auto()              # Dedos separados, cursor livre
    PINCH_STARTED = auto()     # Pinça detectada, aguardando intenção (tap vs drag)
    DRAGGING = auto()          # Arrastando (mouseDown ativo)
    WAIT_DOUBLE_TAP = auto()   # Tap concluído, aguardando segundo tap (ou timeout)


class ClickDragGesture(BaseGesture):
    """
    Gesto unificado: clique, duplo clique e arraste via pinça.

    Usa timing para diferenciar automaticamente:
    - Tap rápido = clique
    - Dois taps rápidos = duplo clique
    - Segurar = drag
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._phase = _Phase.IDLE
        self._transition_frames = 0

        # Timers
        self._pinch_start_time: float = 0.0   # Quando a pinça atual começou
        self._last_tap_time: float = 0.0       # Quando o último tap terminou

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Detecta pinça e decide entre clique, duplo clique ou drag.
        """
        if not hand_states or not hand_states[0].is_valid:
            return None

        hand = hand_states[0]
        # Ponto de referência do cursor: o centro da palma é muito mais 
        # estável que a ponta do indicador durante os gestos de pinça,
        # evitando que o mouse 'fuja' do alvo ao fechar/abrir os dedos.
        ref_point = hand.palm_center
        now = time.time()

        # Distância polegar-indicador normalizada pelo tamanho da mão (scale-invariant)
        pinch_dist = hand.scaled_distance_between(THUMB_TIP, INDEX_TIP)
        is_pinching = pinch_dist < self._config.pinch_grab_activate
        is_released = pinch_dist > self._config.pinch_grab_deactivate

        # ── MÁQUINA DE ESTADOS ──

        if self._phase == _Phase.IDLE:
            if is_pinching:
                # Confirmação por frames (anti-flicker)
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _Phase.PINCH_STARTED
                    self._pinch_start_time = now
                    self._transition_frames = 0
            else:
                self._transition_frames = 0

            # Cursor livre
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=ref_point.x, y=ref_point.y,
            )

        elif self._phase == _Phase.PINCH_STARTED:
            # Pinça ativa — decidir se é tap ou drag baseado no tempo
            pinch_duration = now - self._pinch_start_time

            if is_released:
                # Soltou rápido → é um TAP
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._transition_frames = 0

                    # Verificar se é segundo tap (duplo clique)
                    time_since_last_tap = now - self._last_tap_time
                    if time_since_last_tap < DOUBLE_TAP_WINDOW and self._last_tap_time > 0:
                        # Duplo clique!
                        self._phase = _Phase.IDLE
                        self._last_tap_time = 0
                        logger.debug("Gesto: DUPLO CLIQUE")
                        return GestureAction(
                            action_type=ActionType.MOUSE_DOUBLE_CLICK,
                            gesture_name=self.name,
                            x=ref_point.x, y=ref_point.y,
                        )
                    else:
                        # Primeiro tap → aguardar possível segundo
                        self._phase = _Phase.WAIT_DOUBLE_TAP
                        self._last_tap_time = now
                        logger.debug("Gesto: tap detectado, aguardando duplo")
            else:
                self._transition_frames = 0

                if pinch_duration >= DRAG_MIN_DURATION:
                    # Segurou por tempo suficiente → iniciar DRAG
                    self._phase = _Phase.DRAGGING
                    self._last_tap_time = 0  # Cancelar duplo clique pendente
                    logger.debug("Gesto: DRAG iniciado")
                    return GestureAction(
                        action_type=ActionType.MOUSE_DOWN,
                        gesture_name=self.name,
                        x=ref_point.x, y=ref_point.y,
                    )

            # Enquanto decide, mover cursor
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=ref_point.x, y=ref_point.y,
            )

        elif self._phase == _Phase.WAIT_DOUBLE_TAP:
            # Aguardando segundo tap ou timeout

            if is_pinching:
                # Novo pinch começando — pode ser o segundo tap
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _Phase.PINCH_STARTED
                    self._pinch_start_time = now
                    self._transition_frames = 0
            else:
                self._transition_frames = 0

            # Verificar timeout do duplo clique
            time_since_last_tap = now - self._last_tap_time
            if time_since_last_tap >= DOUBLE_TAP_WINDOW:
                # Timeout → confirmar como clique simples
                self._phase = _Phase.IDLE
                self._last_tap_time = 0
                logger.debug("Gesto: CLIQUE SIMPLES (timeout duplo)")
                return GestureAction(
                    action_type=ActionType.MOUSE_CLICK,
                    gesture_name=self.name,
                    x=ref_point.x, y=ref_point.y,
                )

            # Mover cursor enquanto aguarda
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=ref_point.x, y=ref_point.y,
            )

        elif self._phase == _Phase.DRAGGING:
            if is_released:
                self._transition_frames += 1
                if self._transition_frames >= self._config.pinch_grab_confirm_frames:
                    self._phase = _Phase.IDLE
                    self._transition_frames = 0
                    logger.debug("Gesto: DRAG finalizado (mouseUp)")
                    return GestureAction(
                        action_type=ActionType.MOUSE_UP,
                        gesture_name=self.name,
                        x=ref_point.x, y=ref_point.y,
                    )
            else:
                self._transition_frames = 0

            # Arrastando
            return GestureAction(
                action_type=ActionType.MOUSE_MOVE,
                gesture_name=self.name,
                x=ref_point.x, y=ref_point.y,
            )

        return None

    @property
    def name(self) -> str:
        return "Pinch Grab"

    @property
    def priority(self) -> int:
        return 10

    def reset(self):
        self._phase = _Phase.IDLE
        self._transition_frames = 0
        self._pinch_start_time = 0
        self._last_tap_time = 0

    @property
    def current_phase(self) -> str:
        return self._phase.name
