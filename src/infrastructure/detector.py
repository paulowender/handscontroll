"""
detector.py — Wrapper para MediaPipe HandLandmarker.

Encapsula a API MediaPipe Tasks para detecção de landmarks
da mão, fornecendo uma interface limpa e desacoplada.
Usa o modo LIVE_STREAM para processamento assíncrono em tempo real.
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Optional, Callable

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from src.config import DetectorConfig, MODEL_PATH
from src.infrastructure.model_downloader import ensure_model_available

logger = logging.getLogger(__name__)


@dataclass
class DetectionResult:
    """
    Resultado da detecção de mão, desacoplado da estrutura do MediaPipe.

    Attributes:
        landmarks: Lista de 21 landmarks normalizados (x, y, z no espaço da imagem).
        world_landmarks: Lista de 21 landmarks em coordenadas do mundo (metros).
        handedness: 'Left' ou 'Right' (do ponto de vista da pessoa na câmera).
        timestamp_ms: Timestamp do frame processado.
    """
    landmarks: list = field(default_factory=list)
    world_landmarks: list = field(default_factory=list)
    handedness: str = "Unknown"
    timestamp_ms: int = 0


class HandDetector:
    """
    Wrapper para o MediaPipe HandLandmarker.

    Usa o modo LIVE_STREAM com callback assíncrono para performance
    máxima. Os resultados são acessíveis via propriedade latest_results.
    Suporta detecção de múltiplas mãos simultaneamente.
    """

    def __init__(self, config: DetectorConfig):
        self._config = config
        self._detector: Optional[vision.HandLandmarker] = None
        # Lista de resultados (uma entrada por mão detectada)
        self._latest_results: list[DetectionResult] = []
        self._frame_count = 0

    def initialize(self) -> "HandDetector":
        """
        Inicializa o detector MediaPipe.

        Garante que o modelo está disponível (download automático se necessário)
        e cria o HandLandmarker com as configurações fornecidas.

        Returns:
            Self para encadeamento.
        """
        model_path = ensure_model_available()

        # Configurar opções do HandLandmarker com callback assíncrono
        base_options = python.BaseOptions(
            model_asset_path=str(model_path)
        )

        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.LIVE_STREAM,
            num_hands=self._config.max_num_hands,
            min_hand_detection_confidence=self._config.min_detection_confidence,
            min_hand_presence_confidence=self._config.min_presence_confidence,
            min_tracking_confidence=self._config.min_tracking_confidence,
            result_callback=self._on_result,
        )

        self._detector = vision.HandLandmarker.create_from_options(options)
        logger.info(
            f"MediaPipe HandLandmarker inicializado "
            f"(max_hands={self._config.max_num_hands})."
        )
        return self

    def _on_result(
        self,
        result: vision.HandLandmarkerResult,
        output_image: mp.Image,
        timestamp_ms: int,
    ):
        """
        Callback chamado pelo MediaPipe quando um resultado está pronto.

        Converte o resultado do MediaPipe para uma lista de DetectionResult
        desacoplados — um por mão detectada.
        """
        if not result.hand_landmarks:
            self._latest_results = []
            return

        results = []
        for i in range(len(result.hand_landmarks)):
            hand_lms = result.hand_landmarks[i]
            world_lms = (
                result.hand_world_landmarks[i]
                if result.hand_world_landmarks and i < len(result.hand_world_landmarks)
                else []
            )

            # Determinar handedness
            handedness = "Unknown"
            if result.handedness and i < len(result.handedness):
                handedness = result.handedness[i][0].category_name

            results.append(DetectionResult(
                landmarks=[
                    {"x": lm.x, "y": lm.y, "z": lm.z}
                    for lm in hand_lms
                ],
                world_landmarks=[
                    {"x": lm.x, "y": lm.y, "z": lm.z}
                    for lm in world_lms
                ],
                handedness=handedness,
                timestamp_ms=timestamp_ms,
            ))

        self._latest_results = results

    def detect_async(self, frame) -> None:
        """
        Envia um frame para detecção assíncrona.

        O resultado estará disponível via latest_results após o callback.

        Args:
            frame: Frame OpenCV (BGR numpy array).
        """
        if self._detector is None:
            raise RuntimeError("Detector não inicializado. Chame initialize() primeiro.")

        # MediaPipe espera imagem RGB
        import cv2
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # Timestamp monotonicamente crescente
        self._frame_count += 1
        timestamp_ms = int(time.time() * 1000)

        try:
            self._detector.detect_async(mp_image, timestamp_ms)
        except Exception as e:
            logger.debug(f"Erro na detecção assíncrona: {e}")

    @property
    def latest_results(self) -> list[DetectionResult]:
        """Retorna a lista de resultados mais recentes (um por mão)."""
        return self._latest_results

    @property
    def latest_result(self) -> Optional[DetectionResult]:
        """Retorna o resultado da primeira mão (compat. retroativa)."""
        return self._latest_results[0] if self._latest_results else None

    def close(self):
        """Libera recursos do detector."""
        if self._detector is not None:
            self._detector.close()
            logger.info("MediaPipe HandLandmarker encerrado.")

    def __enter__(self):
        return self.initialize()

    def __exit__(self, *args):
        self.close()

