"""
camera.py — Captura de vídeo em thread separada.

Usa uma thread dedicada para leitura contínua de frames da webcam,
reduzindo a latência do loop principal de processamento. A thread
pré-carrega o frame mais recente, evitando bloqueio no read().
"""

import logging
import threading
from typing import Optional

import cv2
import numpy as np

from src.config import CameraConfig

logger = logging.getLogger(__name__)


class ThreadedCamera:
    """
    Captura de vídeo em thread separada para reduzir latência.

    A thread roda continuamente, capturando frames da webcam.
    O método read() retorna instantaneamente o último frame capturado,
    sem bloquear o loop principal.
    """

    def __init__(self, config: CameraConfig):
        self._config = config
        self._cap: Optional[cv2.VideoCapture] = None
        self._frame: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> "ThreadedCamera":
        """
        Inicializa a câmera e inicia a thread de captura.

        Returns:
            Self para encadeamento.

        Raises:
            RuntimeError: Se a câmera não puder ser aberta.
        """
        self._cap = cv2.VideoCapture(self._config.device_index)

        if not self._cap.isOpened():
            raise RuntimeError(
                f"Não foi possível abrir a câmera (índice {self._config.device_index}). "
                "Verifique se a webcam está conectada e não está sendo usada por outro programa."
            )

        # Configurar resolução e FPS
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._config.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._config.height)
        self._cap.set(cv2.CAP_PROP_FPS, self._config.fps)

        # Reduzir o buffer interno do OpenCV para mínimo (1 frame)
        # Isso evita atraso acumulado na fila de frames
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # Ler primeiro frame para validar
        ret, frame = self._cap.read()
        if not ret:
            raise RuntimeError("Câmera aberta mas não conseguiu capturar frame inicial.")

        self._frame = frame
        self._running = True

        # Thread daemon: encerra automaticamente quando o programa principal sair
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

        actual_w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        actual_fps = self._cap.get(cv2.CAP_PROP_FPS)
        logger.info(
            f"Câmera iniciada: {actual_w}x{actual_h} @ {actual_fps:.0f}fps "
            f"(device {self._config.device_index})"
        )

        return self

    def _capture_loop(self):
        """Loop contínuo de captura de frames (roda na thread)."""
        while self._running:
            ret, frame = self._cap.read()
            if ret:
                with self._lock:
                    self._frame = frame
            else:
                logger.warning("Falha ao capturar frame da câmera.")

    def read(self) -> Optional[np.ndarray]:
        """
        Retorna o frame mais recente capturado pela thread.

        Returns:
            Frame como numpy array (BGR) ou None se não disponível.
        """
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    @property
    def frame_size(self) -> tuple[int, int]:
        """Retorna (largura, altura) do frame atual."""
        if self._cap is not None:
            return (
                int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            )
        return (self._config.width, self._config.height)

    def release(self):
        """Para a thread e libera recursos da câmera."""
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self._cap is not None:
            self._cap.release()
        logger.info("Câmera liberada.")

    def __enter__(self):
        return self.start()

    def __exit__(self, *args):
        self.release()
