"""
smoother.py — Filtro Exponential Moving Average (EMA) para suavização de coordenadas.

Elimina o jittering (tremor) do cursor causado por variações naturais
na detecção de landmarks. A suavização aplica um filtro EMA onde:

    smoothed = alpha * current + (1 - alpha) * previous

- alpha alto (0.7-1.0): mais responsivo, menos suave
- alpha baixo (0.1-0.3): mais suave, menos responsivo
"""

import logging
from typing import Optional

from src.config import SmootherConfig

logger = logging.getLogger(__name__)


class ExponentialMovingAverage:
    """
    Filtro EMA para suavização de coordenadas 2D.

    Mantém estado interno da última posição suavizada
    e aplica interpolação exponencial a cada novo ponto.
    """

    def __init__(self, config: SmootherConfig):
        self._alpha = config.alpha
        self._prev_x: Optional[float] = None
        self._prev_y: Optional[float] = None

    def smooth(self, x: float, y: float) -> tuple[float, float]:
        """
        Aplica suavização EMA a um par de coordenadas.

        Na primeira chamada, retorna as coordenadas sem suavização
        (não há histórico para interpolar).

        Args:
            x: Coordenada X atual.
            y: Coordenada Y atual.

        Returns:
            Tuple (smoothed_x, smoothed_y).
        """
        if self._prev_x is None or self._prev_y is None:
            # Primeiro ponto: inicializar sem suavização
            self._prev_x = x
            self._prev_y = y
            return (x, y)

        # Fórmula EMA: smoothed = alpha * current + (1 - alpha) * previous
        smoothed_x = self._alpha * x + (1.0 - self._alpha) * self._prev_x
        smoothed_y = self._alpha * y + (1.0 - self._alpha) * self._prev_y

        self._prev_x = smoothed_x
        self._prev_y = smoothed_y

        return (smoothed_x, smoothed_y)

    def reset(self):
        """Reseta o estado do filtro (útil quando a mão sai do campo de visão)."""
        self._prev_x = None
        self._prev_y = None

    @property
    def alpha(self) -> float:
        """Fator de suavização atual."""
        return self._alpha

    @alpha.setter
    def alpha(self, value: float):
        """Atualiza o fator de suavização (clamped entre 0.05 e 1.0)."""
        self._alpha = max(0.05, min(1.0, value))
