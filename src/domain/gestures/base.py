"""
base.py — Interface abstrata para todos os gestos (ABC).

Define o contrato que todo módulo de gesto deve implementar,
seguindo o princípio Open/Closed: novos gestos podem ser adicionados
sem modificar o engine ou os gestos existentes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional

from src.domain.hand_state import HandState


class ActionType(Enum):
    """Tipos de ações que um gesto pode disparar."""
    NONE = auto()
    MOUSE_MOVE = auto()
    MOUSE_DOWN = auto()
    MOUSE_UP = auto()
    MOUSE_CLICK = auto()
    MOUSE_DOUBLE_CLICK = auto()
    MOUSE_RIGHT_CLICK = auto()
    SCROLL = auto()
    KEY_PRESS = auto()
    VOLUME_UP = auto()
    VOLUME_DOWN = auto()
    PLAY_PAUSE = auto()
    
    # Bimanual Actions
    SHOW_DESKTOP = auto()
    SWITCH_WINDOW_NEXT = auto()
    SWITCH_WINDOW_PREV = auto()
    CLOSE_WINDOW = auto()
    
    # Bimanual Carousel Mode
    CAROUSEL_HOLD = auto()
    CAROUSEL_TAB = auto()
    CAROUSEL_SHIFT_TAB = auto()
    CAROUSEL_RELEASE = auto()


@dataclass
class GestureAction:
    """
    Ação resultante de um gesto detectado.

    Attributes:
        action_type: Tipo da ação a executar.
        gesture_name: Nome do gesto que gerou a ação.
        x: Coordenada X normalizada (para MOUSE_MOVE).
        y: Coordenada Y normalizada (para MOUSE_MOVE).
        scroll_amount: Quantidade de scroll (para SCROLL).
        key: Tecla a pressionar (para KEY_PRESS).
    """
    action_type: ActionType
    gesture_name: str = ""
    x: float = 0.0
    y: float = 0.0
    scroll_amount: int = 0
    key: str = ""


class BaseGesture(ABC):
    """
    Interface abstrata para módulos de reconhecimento de gestos.

    Cada gesto implementa:
    - detect(): Analisa o HandState e retorna uma GestureAction (ou None).
    - name: Nome legível para debug/overlay.
    - priority: Prioridade para resolução de conflitos (maior = preferido).

    Princípios:
    - Liskov Substitution: qualquer gesto pode substituir outro na lista.
    - Interface Segregation: apenas detect() e metadados são exigidos.
    """

    @abstractmethod
    def detect(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Analisa o estado da(s) mão(s) e identifica se o gesto está ocorrendo.

        Args:
            hand_states: Lista de estados das mãos detectadas (pode ter 0, 1 ou 2).

        Returns:
            GestureAction se o gesto foi detectado, None caso contrário.
        """
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Nome legível do gesto (para debug e overlay)."""
        ...

    @property
    @abstractmethod
    def priority(self) -> int:
        """
        Prioridade do gesto (maior = mais importante).

        Usado para resolver conflitos quando múltiplos gestos são
        detectados simultaneamente. Exemplo:
        - Click/Drag: 10 (mais prioritário)
        - Pinch: 20
        - Volume: 15
        - AirTap: 25 (mais prioritário, pois é momentâneo)
        """
        ...

    def reset(self):
        """
        Reseta o estado interno do gesto.

        Chamado quando a mão sai do campo de visão ou quando
        o sistema precisa reiniciar o estado dos gestos.
        Override opcional.
        """
        pass
