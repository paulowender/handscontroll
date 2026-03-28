"""
smoother.py — Filtro EMA com velocity gate para suavização de coordenadas.

Combina dois mecanismos:
1. Exponential Moving Average (EMA): elimina jittering do cursor
2. Velocity Gate: ignora movimentos rápidos demais (reposicionamento da mão)

Quando a distância entre frames excede max_velocity, o cursor congela
na posição anterior e aguarda a mão estabilizar (settle_frames abaixo
do threshold) antes de retomar o controle.
"""

import logging
import math
from typing import Optional

from src.config import SmootherConfig

logger = logging.getLogger(__name__)


class ExponentialMovingAverage:
    """
    Filtro EMA com velocity gate para suavização de coordenadas 2D.

    O velocity gate detecta movimentos abruptos (reposicionamento)
    e congela o cursor até a mão estabilizar na nova posição.
    """

    def __init__(self, config: SmootherConfig):
        self._alpha = config.alpha
        self._max_velocity = config.max_velocity
        self._settle_frames_required = config.settle_frames

        # Estado do filtro EMA
        self._prev_x: Optional[float] = None
        self._prev_y: Optional[float] = None

        # Estado do velocity gate
        self._raw_prev_x: Optional[float] = None
        self._raw_prev_y: Optional[float] = None
        self._frozen = False
        self._settle_count = 0

    def smooth(self, x: float, y: float) -> tuple[float, float]:
        """
        Aplica suavização EMA com velocity gate.

        Se o movimento entre frames for muito rápido (reposicionamento),
        o cursor congela e retorna a posição anterior. Quando a mão
        estabiliza por settle_frames consecutivos, reinicia a partir
        da nova posição.

        Args:
            x: Coordenada X atual (normalizada).
            y: Coordenada Y atual (normalizada).

        Returns:
            Tuple (smoothed_x, smoothed_y). Posição congelada durante reposicionamento.
        """
        # ── Velocity gate: verificar distância desde a última posição raw ──
        if self._raw_prev_x is not None and self._raw_prev_y is not None:
            dx = x - self._raw_prev_x
            dy = y - self._raw_prev_y
            velocity = math.sqrt(dx * dx + dy * dy)

            if velocity > self._max_velocity:
                # Movimento rápido demais → congelar cursor
                if not self._frozen:
                    logger.debug(f"Velocity gate: CONGELADO (v={velocity:.3f})")
                self._frozen = True
                self._settle_count = 0
                # Atualizar posição raw mas NÃO mover o cursor
                self._raw_prev_x = x
                self._raw_prev_y = y
                # Retornar posição congelada (última posição suavizada válida)
                if self._prev_x is not None:
                    return (self._prev_x, self._prev_y)
                return (x, y)

            elif self._frozen:
                # Velocidade normal mas estamos congelados → contar frames estáveis
                self._settle_count += 1
                if self._settle_count >= self._settle_frames_required:
                    # Mão estabilizou → descongelar e reiniciar EMA na nova posição
                    logger.debug(f"Velocity gate: DESCONGELADO após {self._settle_count} frames")
                    self._frozen = False
                    self._settle_count = 0
                    # Reiniciar EMA na posição atual (sem salto)
                    self._prev_x = x
                    self._prev_y = y
                    self._raw_prev_x = x
                    self._raw_prev_y = y
                    return (x, y)
                else:
                    # Ainda aguardando estabilização
                    self._raw_prev_x = x
                    self._raw_prev_y = y
                    if self._prev_x is not None:
                        return (self._prev_x, self._prev_y)
                    return (x, y)

        # Atualizar posição raw
        self._raw_prev_x = x
        self._raw_prev_y = y

        # ── Filtro EMA normal ──
        if self._prev_x is None or self._prev_y is None:
            self._prev_x = x
            self._prev_y = y
            return (x, y)

        smoothed_x = self._alpha * x + (1.0 - self._alpha) * self._prev_x
        smoothed_y = self._alpha * y + (1.0 - self._alpha) * self._prev_y

        self._prev_x = smoothed_x
        self._prev_y = smoothed_y

        return (smoothed_x, smoothed_y)

    def reset(self):
        """Reseta todo o estado (EMA + velocity gate)."""
        self._prev_x = None
        self._prev_y = None
        self._raw_prev_x = None
        self._raw_prev_y = None
        self._frozen = False
        self._settle_count = 0

    @property
    def is_frozen(self) -> bool:
        """Retorna se o cursor está congelado por velocity gate."""
        return self._frozen

    @property
    def alpha(self) -> float:
        """Fator de suavização atual."""
        return self._alpha

    @alpha.setter
    def alpha(self, value: float):
        """Atualiza o fator de suavização (clamped entre 0.05 e 1.0)."""
        self._alpha = max(0.05, min(1.0, value))
