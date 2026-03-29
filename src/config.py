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
    max_num_hands: int = 2
    min_detection_confidence: float = 0.7
    min_tracking_confidence: float = 0.5
    min_presence_confidence: float = 0.5


@dataclass(frozen=True)
class SmootherConfig:
    """Configurações do filtro de suavização EMA."""
    # Alpha menor = mais suave (menos responsivo)
    # Alpha maior = menos suave (mais responsivo)
    alpha: float = 0.20
    # Velocity gate: distância normalizada máxima entre frames consecutivos.
    # Acima disso é considerado reposicionamento e o cursor congela.
    max_velocity: float = 0.15
    # Frames consecutivos abaixo do threshold para retomar o controle
    # Evita que o cursor "pule" quando a mão para de repente após reposicionar.
    settle_frames: int = 2


@dataclass(frozen=True)
class GestureConfig:
    """Limiares para detecção de gestos."""
    # --- Pinch Grab (Click / Drag via polegar+indicador) ---
    # Valores agora são proporcionais à escala da palma (normalizados na classe HandState)
    # Ex: 0.30 significa que a distância da pinça é 30% do comprimento da palma.
    pinch_grab_activate: float = 0.30
    # Distância mínima para desativar grab (histerese evita flutuação)
    pinch_grab_deactivate: float = 0.45
    # Frames mínimos na transição antes de confirmar (anti-flicker)
    pinch_grab_confirm_frames: int = 2

    # --- Right Click (Clique Direito) ---
    # Polegar + dedo médio
    right_click_activate: float = 0.30
    right_click_deactivate: float = 0.45

    # --- Scroll Gesture (Rolagem com dois dedos) ---
    # Fator de sensibilidade (pixels de scroll por unidade de distância Y)
    scroll_sensitivity: float = 80.0
    # Ignorar movimentos menores que essa variação (anti-jitter)
    scroll_deadzone: float = 0.01

    # --- Two-Hand Zoom (Zoom com duas mãos abertas) ---
    # Distância mínima entre palmas para ativar zoom (normalizada 0-1)
    zoom_min_palm_distance: float = 0.15
    # Fator de escala: converte delta de distância em scroll amount
    zoom_sensitivity: float = 25.0
    # Zoom máximo por frame (evita saltos bruscos)
    zoom_max_scroll_per_frame: int = 8
    # Dedos mínimos estendidos em cada mão para considerar "palma aberta"
    zoom_min_fingers_open: int = 4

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

    # --- Bimanual: Show Desktop ---
    # Quanto as mãos devem cair juntas no eixo Y (proporcional ao tamanho do frame)
    show_desktop_deadzone: float = 0.15

    # --- Bimanual: Close Window (Alt+F4) ---
    # Distância vertical da martelada do pulso
    close_window_deadzone: float = 0.20

    # --- Bimanual: Switch Window (Alt+Tab) ---
    # Proporcional à distância do delta x no frame vs tamanho da tela
    switch_window_deadzone: float = 0.20
    # Segundos antes de aceitar outro switch (para não metralhar Alt+Tab)
    switch_window_cooldown: float = 1.0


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
