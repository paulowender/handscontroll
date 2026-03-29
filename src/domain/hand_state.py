"""
hand_state.py — Representação do estado da mão detectada.

Contém dataclasses que encapsulam todos os dados derivados dos landmarks
detectados pelo MediaPipe, fornecendo métodos utilitários para cálculos
geométricos usados pelos módulos de gesto.
"""

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np


# ============================================================
# Índices dos landmarks do MediaPipe Hand (21 pontos)
# ============================================================
# Pulso
WRIST = 0

# Polegar
THUMB_CMC = 1
THUMB_MCP = 2
THUMB_IP = 3
THUMB_TIP = 4

# Indicador
INDEX_MCP = 5
INDEX_PIP = 6
INDEX_DIP = 7
INDEX_TIP = 8

# Médio
MIDDLE_MCP = 9
MIDDLE_PIP = 10
MIDDLE_DIP = 11
MIDDLE_TIP = 12

# Anelar
RING_MCP = 13
RING_PIP = 14
RING_DIP = 15
RING_TIP = 16

# Mínimo
PINKY_MCP = 17
PINKY_PIP = 18
PINKY_DIP = 19
PINKY_TIP = 20

# Agrupamento das pontas dos dedos para iteração
FINGERTIP_INDICES = [THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP]
FINGER_MCP_INDICES = [THUMB_MCP, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]
FINGER_PIP_INDICES = [THUMB_IP, INDEX_PIP, MIDDLE_PIP, RING_PIP, PINKY_PIP]


@dataclass
class Point3D:
    """Ponto 3D normalizado."""
    x: float
    y: float
    z: float


@dataclass
class HandState:
    """
    Estado completo da mão em um frame específico.

    Calcula propriedades derivadas (dedos estendidos, mão aberta/fechada,
    centro da palma) a partir dos landmarks brutos do MediaPipe.
    """
    # Landmarks normalizados (coordenadas da imagem, 0-1)
    landmarks: list[dict] = field(default_factory=list)
    # Landmarks em coordenadas do mundo (metros)
    world_landmarks: list[dict] = field(default_factory=list)
    # Lateralidade da mão
    handedness: str = "Unknown"
    # Timestamp do frame
    timestamp_ms: int = 0

    def __post_init__(self):
        """Pré-calcula propriedades derivadas após a inicialização."""
        self._fingers_extended: Optional[list[bool]] = None
        self._palm_center: Optional[Point3D] = None

    @property
    def is_valid(self) -> bool:
        """Verifica se o estado contém landmarks válidos (21 pontos)."""
        return len(self.landmarks) == 21

    @property
    def palm_center(self) -> Point3D:
        """
        Calcula o centro aproximado da palma.

        Usa a média dos MCPs dos 5 dedos + pulso como referência.
        """
        if self._palm_center is not None:
            return self._palm_center

        if not self.is_valid:
            return Point3D(0.5, 0.5, 0.0)

        # Pontos que formam a palma
        palm_indices = [WRIST, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]
        xs = [self.landmarks[i]["x"] for i in palm_indices]
        ys = [self.landmarks[i]["y"] for i in palm_indices]
        zs = [self.landmarks[i]["z"] for i in palm_indices]

        self._palm_center = Point3D(
            x=sum(xs) / len(xs),
            y=sum(ys) / len(ys),
            z=sum(zs) / len(zs),
        )
        return self._palm_center

    @property
    def index_tip(self) -> Point3D:
        """Retorna a posição da ponta do indicador."""
        if not self.is_valid:
            return Point3D(0.5, 0.5, 0.0)
        lm = self.landmarks[INDEX_TIP]
        return Point3D(x=lm["x"], y=lm["y"], z=lm["z"])

    @property
    def thumb_tip(self) -> Point3D:
        """Retorna a posição da ponta do polegar."""
        if not self.is_valid:
            return Point3D(0.5, 0.5, 0.0)
        lm = self.landmarks[THUMB_TIP]
        return Point3D(x=lm["x"], y=lm["y"], z=lm["z"])

    @property
    def fingers_extended(self) -> list[bool]:
        """
        Determina quais dedos estão estendidos.

        Para o polegar: compara a distância do tip ao MCP com a distância do IP ao MCP.
        Para os outros dedos: compara a posição Y do tip com a do PIP
        (tip acima do PIP = estendido, considerando que Y cresce para baixo).

        Returns:
            Lista de 5 booleanos [polegar, indicador, médio, anelar, mínimo].
        """
        if self._fingers_extended is not None:
            return self._fingers_extended

        if not self.is_valid:
            return [False] * 5

        extended = []

        # Polegar: usa distância horizontal em relação ao MCP
        # Considerando handedness para determinar a direção
        thumb_tip = self.landmarks[THUMB_TIP]
        thumb_ip = self.landmarks[THUMB_IP]
        thumb_mcp = self.landmarks[THUMB_MCP]

        # Polegar estendido se a ponta está mais longe do MCP que o IP
        thumb_tip_dist = self.distance_between(THUMB_TIP, THUMB_MCP)
        thumb_ip_dist = self.distance_between(THUMB_IP, THUMB_MCP)
        extended.append(thumb_tip_dist > thumb_ip_dist)

        # Outros dedos: tip acima (menor Y) do PIP = estendido
        finger_groups = [
            (INDEX_TIP, INDEX_PIP),
            (MIDDLE_TIP, MIDDLE_PIP),
            (RING_TIP, RING_PIP),
            (PINKY_TIP, PINKY_PIP),
        ]

        for tip_idx, pip_idx in finger_groups:
            tip_y = self.landmarks[tip_idx]["y"]
            pip_y = self.landmarks[pip_idx]["y"]
            extended.append(tip_y < pip_y)

        self._fingers_extended = extended
        return self._fingers_extended

    @property
    def is_open(self) -> bool:
        """Mão aberta: pelo menos 4 dedos estendidos."""
        return sum(self.fingers_extended) >= 4

    @property
    def is_closed(self) -> bool:
        """Mão fechada: no máximo 1 dedo estendido."""
        return sum(self.fingers_extended) <= 1

    @property
    def is_fist(self) -> bool:
        """Alias para is_closed."""
        return self.is_closed

    @property
    def is_peace(self) -> bool:
        """Sinal da paz (V): Apenas indicador e médio estendidos."""
        ext = self.fingers_extended
        return ext[1] and ext[2] and not ext[0] and not ext[3] and not ext[4]

    @property
    def num_fingers_extended(self) -> int:
        """Número de dedos estendidos."""
        return sum(self.fingers_extended)

    def distance_between(self, idx_a: int, idx_b: int) -> float:
        """
        Calcula a distância euclidiana 2D entre dois landmarks.

        Args:
            idx_a: Índice do primeiro landmark.
            idx_b: Índice do segundo landmark.

        Returns:
            Distância euclidiana normalizada (entre 0 e 1, relativa ao frame).
        """
        if not self.is_valid:
            return 0.0

        a = self.landmarks[idx_a]
        b = self.landmarks[idx_b]

        return math.sqrt(
            (a["x"] - b["x"]) ** 2 +
            (a["y"] - b["y"]) ** 2
        )

    @property
    def palm_scale(self) -> float:
        """
        Calcula o tamanho da palma como fator de escala (0-1).
        Útil para tornar a detecção de gestos invariante em relação
        à distância da mão para a câmera.
        Ponto de referência: Distância do Pulso (WRIST) até o início do dedo Médio (MIDDLE_MCP).
        """
        return self.distance_between(WRIST, MIDDLE_MCP)

    def scaled_distance_between(self, idx_a: int, idx_b: int) -> float:
        """
        Calcula a distância entre 2 landmarks proporcional ao tamanho da mão.
        Se a distância for igual ao tamanho da palma, o retorno é 1.0.

        Isso garante que um threshold ajustado permaneça igual independente
        se a pessoa está colada na câmera ou a 2 metros de distância.
        """
        scale = self.palm_scale
        if scale <= 0.001:  # Prevenir divisão por zero
            return float('inf')
        return self.distance_between(idx_a, idx_b) / scale

    def distance_3d_between(self, idx_a: int, idx_b: int) -> float:
        """
        Calcula a distância euclidiana 3D entre dois landmarks.

        Args:
            idx_a: Índice do primeiro landmark.
            idx_b: Índice do segundo landmark.

        Returns:
            Distância euclidiana 3D normalizada.
        """
        if not self.is_valid:
            return 0.0

        a = self.landmarks[idx_a]
        b = self.landmarks[idx_b]

        return math.sqrt(
            (a["x"] - b["x"]) ** 2 +
            (a["y"] - b["y"]) ** 2 +
            (a["z"] - b["z"]) ** 2
        )

    def angle_between(self, idx_a: int, idx_b: int, idx_c: int) -> float:
        """
        Calcula o ângulo formado por três landmarks (em graus).

        O ângulo é medido no ponto B (vértice).

        Args:
            idx_a: Primeiro ponto.
            idx_b: Vértice (ponto central).
            idx_c: Terceiro ponto.

        Returns:
            Ângulo em graus (0-180).
        """
        if not self.is_valid:
            return 0.0

        a = np.array([self.landmarks[idx_a]["x"], self.landmarks[idx_a]["y"]])
        b = np.array([self.landmarks[idx_b]["x"], self.landmarks[idx_b]["y"]])
        c = np.array([self.landmarks[idx_c]["x"], self.landmarks[idx_c]["y"]])

        # Vetores do vértice para os outros pontos
        ba = a - b
        bc = c - b

        # Ângulo via produto escalar
        cos_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        angle = np.degrees(np.arccos(cos_angle))

        return float(angle)

    def rotation_angle_thumb_index(self) -> float:
        """
        Calcula o ângulo de rotação entre polegar e indicador.

        Usa atan2 para obter o ângulo em graus (-180 a 180),
        útil para o gesto de controle de volume/rotação.
        """
        if not self.is_valid:
            return 0.0

        thumb = self.landmarks[THUMB_TIP]
        index = self.landmarks[INDEX_TIP]

        dx = index["x"] - thumb["x"]
        dy = index["y"] - thumb["y"]

        return math.degrees(math.atan2(dy, dx))

    def get_world_z(self, idx: int) -> float:
        """
        Retorna a coordenada Z no espaço do mundo para um landmark.

        Usado para detectar aproximação/afastamento da câmera
        (gesto de "air tap").

        Args:
            idx: Índice do landmark.

        Returns:
            Coordenada Z em metros (menor = mais perto da câmera).
        """
        if not self.world_landmarks or idx >= len(self.world_landmarks):
            return 0.0
        return self.world_landmarks[idx]["z"]
