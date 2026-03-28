"""
config.py — Configurações centralizadas do HandsControll.

Concentra todos os parâmetros configuráveis do sistema em um único local,
facilitando ajustes sem modificar a lógica de negócio.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path


# ============================================================
# Diretórios do projeto (resolvidos a partir da raiz do pacote)
# ============================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
MODEL_FILENAME = "hand_landmarker.task"
MODEL_PATH = MODELS_DIR / MODEL_FILENAME

# URL oficial do modelo float16 do MediaPipe Hand Landmarker
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)


@dataclass(frozen=True)
class CameraConfig:
    """Configurações da câmera."""
    device_index: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30


@dataclass(frozen=True)
class DetectorConfig:
    """Configurações do MediaPipe HandLandmarker."""
    max_num_hands: int = 1
    min_detection_confidence: float = 0.7
    min_tracking_confidence: float = 0.5
    min_presence_confidence: float = 0.5


@dataclass(frozen=True)
class SmootherConfig:
    """Configurações do filtro de suavização EMA."""
    # Alpha menor = mais suave (menos responsivo)
    # Alpha maior = menos suave (mais responsivo)
    alpha: float = 0.35


@dataclass(frozen=True)
class GestureConfig:
    """Limiares para detecção de gestos."""
    # --- Click / Drag ---
    # Limiar de distância para considerar dedo "dobrado" (normalizado 0-1)
    finger_fold_threshold: float = 0.08
    # Número mínimo de dedos dobrados para considerar "mão fechada"
    min_closed_fingers: int = 4
    # Histerese: frames mínimos no novo estado antes de confirmar transição
    state_change_frames: int = 3

    # --- Pinch / Zoom ---
    # Distância máxima entre polegar e indicador para ativar pinça
    pinch_activate_distance: float = 0.05
    # Distância mínima para desativar pinça
    pinch_deactivate_distance: float = 0.08
    # Sensibilidade do scroll (pixels por unidade de delta)
    pinch_scroll_sensitivity: float = 800.0

    # --- Volume Rotate ---
    # Variação angular mínima (graus) por frame para ativar ajuste
    volume_angle_threshold: float = 3.0
    # Sensibilidade do ajuste de volume (0-100 por grau)
    volume_sensitivity: float = 0.5

    # --- Air Tap ---
    # Variação mínima no eixo Z para detectar "toque" (world coordinates)
    air_tap_z_threshold: float = 0.03
    # Cooldown em segundos entre taps consecutivos
    air_tap_cooldown: float = 0.5


@dataclass(frozen=True)
class OverlayConfig:
    """Configurações do overlay de debug."""
    # Mostrar overlay por padrão
    enabled: bool = True
    # Cor dos landmarks (BGR)
    landmark_color: tuple = (0, 255, 0)
    # Cor das conexões entre landmarks (BGR)
    connection_color: tuple = (0, 200, 0)
    # Tamanho dos pontos de landmark
    landmark_radius: int = 4
    # Espessura das linhas de conexão
    connection_thickness: int = 2


@dataclass
class AppConfig:
    """
    Configuração global da aplicação.
    Agrupa todas as sub-configurações em um único objeto
    para facilitar injeção de dependência.
    """
    camera: CameraConfig = field(default_factory=CameraConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    smoother: SmootherConfig = field(default_factory=SmootherConfig)
    gesture: GestureConfig = field(default_factory=GestureConfig)
    overlay: OverlayConfig = field(default_factory=OverlayConfig)

    # Título da janela OpenCV
    window_title: str = "HandsControll"
    # Mostrar janela (False = headless, útil para testes)
    show_window: bool = True


def get_display_protocol() -> str:
    """
    Detecta o protocolo de display (X11 ou Wayland).
    Retorna 'x11', 'wayland' ou 'unknown'.
    """
    session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if session_type in ("x11", "wayland"):
        return session_type
    return "unknown"
