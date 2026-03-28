"""
overlay.py — Debug overlay para visualização dos landmarks e estado.

Desenha informações de debug sobre o frame da câmera:
- Landmarks da mão com conexões
- FPS atual
- Gesto ativo e estado da máquina de estados
- Número de dedos estendidos

Toggle com tecla 'D' no loop principal.
"""

import logging
from typing import Optional

import cv2
import numpy as np

from src.config import OverlayConfig
from src.domain.hand_state import HandState

logger = logging.getLogger(__name__)

# Conexões entre landmarks para desenhar o esqueleto da mão
# Cada tupla define uma linha entre dois índices de landmarks
HAND_CONNECTIONS = [
    # Polegar
    (0, 1), (1, 2), (2, 3), (3, 4),
    # Indicador
    (0, 5), (5, 6), (6, 7), (7, 8),
    # Médio
    (5, 9), (9, 10), (10, 11), (11, 12),
    # Anelar
    (9, 13), (13, 14), (14, 15), (15, 16),
    # Mínimo
    (13, 17), (17, 18), (18, 19), (19, 20),
    # Palma
    (0, 17),
]


class DebugOverlay:
    """
    Renderiza informações de debug sobre o frame da câmera.

    Responsável pela apresentação visual, sem lógica de negócio.
    Pode ser ligado/desligado em tempo real.
    """

    def __init__(self, config: OverlayConfig):
        self._config = config
        self._enabled = config.enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    def toggle(self):
        """Alterna a exibição do overlay."""
        self._enabled = not self._enabled
        logger.info(f"Debug overlay {'ativado' if self._enabled else 'desativado'}")

    def draw(
        self,
        frame: np.ndarray,
        hand_state: Optional[HandState],
        fps: float,
        active_gesture: str,
        extra_info: dict = None,
    ) -> np.ndarray:
        """
        Desenha o overlay de debug sobre o frame.

        Args:
            frame: Frame OpenCV (BGR) onde desenhar.
            hand_state: Estado atual da mão (pode ser None se não detectada).
            fps: FPS atual do loop principal.
            active_gesture: Nome do gesto ativo.
            extra_info: Informações extras para exibir (opcional).

        Returns:
            Frame com overlay desenhado.
        """
        if not self._enabled:
            return frame

        h, w = frame.shape[:2]

        # ── Desenhar landmarks e conexões ──
        if hand_state is not None and hand_state.is_valid:
            self._draw_landmarks(frame, hand_state, w, h)
            self._draw_hand_info(frame, hand_state, w, h)

        # ── Desenhar HUD (informações fixas) ──
        self._draw_hud(frame, fps, active_gesture, hand_state, extra_info)

        return frame

    def _draw_landmarks(
        self, frame: np.ndarray, hand_state: HandState, w: int, h: int
    ):
        """Desenha os 21 landmarks e suas conexões."""
        landmarks = hand_state.landmarks

        # Converter landmarks normalizados para pixels
        points = []
        for lm in landmarks:
            px = int(lm["x"] * w)
            py = int(lm["y"] * h)
            points.append((px, py))

        # Desenhar conexões
        for start_idx, end_idx in HAND_CONNECTIONS:
            if start_idx < len(points) and end_idx < len(points):
                cv2.line(
                    frame,
                    points[start_idx],
                    points[end_idx],
                    self._config.connection_color,
                    self._config.connection_thickness,
                )

        # Desenhar pontos dos landmarks
        for i, (px, py) in enumerate(points):
            # Ponta dos dedos em cor diferente (mais visível)
            if i in (4, 8, 12, 16, 20):
                color = (0, 0, 255)  # Vermelho para pontas
                radius = self._config.landmark_radius + 2
            else:
                color = self._config.landmark_color
                radius = self._config.landmark_radius

            cv2.circle(frame, (px, py), radius, color, -1)

    def _draw_hand_info(
        self, frame: np.ndarray, hand_state: HandState, w: int, h: int
    ):
        """Desenha informações da mão próximo à palma."""
        palm = hand_state.palm_center
        px = int(palm.x * w)
        py = int(palm.y * h) - 30

        # Estado da mão
        if hand_state.is_open:
            state_text = "ABERTA"
            state_color = (0, 255, 0)
        elif hand_state.is_closed:
            state_text = "FECHADA"
            state_color = (0, 0, 255)
        else:
            state_text = f"{hand_state.num_fingers_extended} dedos"
            state_color = (0, 255, 255)

        cv2.putText(
            frame, state_text, (px - 30, py),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, state_color, 2
        )

    def _draw_hud(
        self,
        frame: np.ndarray,
        fps: float,
        active_gesture: str,
        hand_state: Optional[HandState],
        extra_info: dict = None,
    ):
        """Desenha o HUD fixo nos cantos do frame."""
        h, w = frame.shape[:2]

        # ── Fundo semi-transparente para o HUD superior ──
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 80), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

        # FPS (canto superior esquerdo)
        fps_color = (0, 255, 0) if fps >= 25 else (0, 255, 255) if fps >= 15 else (0, 0, 255)
        cv2.putText(
            frame, f"FPS: {fps:.0f}", (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, fps_color, 2
        )

        # Gesto ativo (centro superior)
        gesture_text = f"Gesto: {active_gesture}" if active_gesture else "Gesto: Nenhum"
        cv2.putText(
            frame, gesture_text, (10, 55),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2
        )

        # Handedness (canto superior direito)
        if hand_state is not None and hand_state.is_valid:
            hand_text = f"Mao: {hand_state.handedness}"
            text_size = cv2.getTextSize(hand_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            cv2.putText(
                frame, hand_text, (w - text_size[0] - 10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 2
            )

            # Dedos estendidos (ícone visual)
            fingers = hand_state.fingers_extended
            finger_names = ["P", "I", "M", "A", "Mi"]
            finger_x = w - 180
            for i, (name, extended) in enumerate(zip(finger_names, fingers)):
                color = (0, 255, 0) if extended else (100, 100, 100)
                cv2.putText(
                    frame, name, (finger_x + i * 35, 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2
                )

        # ── Info extra (canto inferior) ──
        if extra_info:
            y_pos = h - 20
            for key, value in extra_info.items():
                text = f"{key}: {value}"
                cv2.putText(
                    frame, text, (10, y_pos),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1
                )
                y_pos -= 20

        # ── Instrução de controles ──
        controls_text = "[D] Debug  [Q] Sair  [+/-] Suavizacao"
        text_size = cv2.getTextSize(controls_text, cv2.FONT_HERSHEY_SIMPLEX, 0.4, 1)[0]
        cv2.putText(
            frame, controls_text, (w - text_size[0] - 10, h - 10),
            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1
        )
