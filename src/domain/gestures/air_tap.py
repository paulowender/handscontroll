"""
air_tap.py — Gesto de "toque no ar" para Play/Pause.

Detecta uma aproximação rápida de um ponto específico da mão
em direção à câmera (variação no eixo Z do world landmark).
Simula um "botão invisível" no espaço.

Lógica:
1. Monitorar coordenada Z do landmark da ponta do indicador (world coordinates)
2. Variação rápida negativa em Z (se aproximando) > threshold → tap detectado
3. Cooldown entre taps para evitar múltiplos disparos
"""

import logging
import time
from typing import Optional

from src.config import GestureConfig
from src.domain.hand_state import HandState, INDEX_TIP
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType

logger = logging.getLogger(__name__)


class AirTapGesture(BaseGesture):
    """
    Gesto de toque no ar ("air tap") para disparar Play/Pause.

    Monitora a velocidade de aproximação do dedo indicador em
    direção à câmera usando a coordenada Z dos world landmarks.
    Um movimento rápido de "empurrar" para frente dispara a ação.
    """

    def __init__(self, config: GestureConfig):
        self._config = config
        self._prev_z: Optional[float] = None
        self._last_tap_time: float = 0.0
        # Buffer para suavizar leituras de Z (evitar falsos positivos)
        self._z_velocities: list[float] = []
        self._velocity_buffer_size = 3

    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Detecta um air tap (aproximação rápida no eixo Z).

        O tap é confirmado apenas quando há uma mudança consistente
        de velocidade no eixo Z ao longo de múltiplos frames.
        Usa a primeira mão detectada.
        """
        if not hand_states or not hand_states[0].is_valid:
            return None

        hand_state = hand_states[0]

        # Usar world landmarks para obter coordenada Z real (em metros)
        current_z = hand_state.get_world_z(INDEX_TIP)

        if self._prev_z is None:
            self._prev_z = current_z
            return None

        # Calcular velocidade de variação em Z
        z_velocity = current_z - self._prev_z
        self._prev_z = current_z

        # Adicionar velocidade ao buffer circular
        self._z_velocities.append(z_velocity)
        if len(self._z_velocities) > self._velocity_buffer_size:
            self._z_velocities.pop(0)

        # Verificar se a média de velocidades indica um tap
        # (velocidade negativa = se aproximando da câmera)
        if len(self._z_velocities) < self._velocity_buffer_size:
            return None

        avg_velocity = sum(self._z_velocities) / len(self._z_velocities)

        # Verificar threshold e cooldown
        now = time.time()
        if (
            avg_velocity < -self._config.air_tap_z_threshold
            and (now - self._last_tap_time) > self._config.air_tap_cooldown
        ):
            self._last_tap_time = now
            self._z_velocities.clear()
            logger.debug(f"Air Tap detectado! (avg_velocity={avg_velocity:.4f})")
            return GestureAction(
                action_type=ActionType.PLAY_PAUSE,
                gesture_name=self.name,
            )

        return None

    @property
    def name(self) -> str:
        return "Air Tap (Play/Pause)"

    @property
    def priority(self) -> int:
        # Prioridade mais alta — evento momentâneo, não conflita com contínuos
        return 25

    def reset(self):
        """Reseta o estado do air tap."""
        self._prev_z = None
        self._z_velocities.clear()
