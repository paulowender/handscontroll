"""
model_downloader.py — Download automático do modelo MediaPipe.

Verifica se o arquivo hand_landmarker.task existe no diretório de modelos
e faz o download automaticamente se necessário.
"""

import logging
import urllib.request
from pathlib import Path

from src.config import MODEL_URL, MODEL_PATH, MODELS_DIR

logger = logging.getLogger(__name__)


def ensure_model_available() -> Path:
    """
    Garante que o modelo MediaPipe HandLandmarker está disponível.

    Verifica se o arquivo já existe. Se não, faz o download da URL oficial.
    Cria o diretório de modelos se necessário.

    Returns:
        Path para o arquivo do modelo.

    Raises:
        RuntimeError: Se o download falhar.
    """
    if MODEL_PATH.exists():
        logger.info(f"Modelo encontrado: {MODEL_PATH}")
        return MODEL_PATH

    # Criar diretório se não existir
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    logger.info(f"Modelo não encontrado. Baixando de {MODEL_URL}...")
    logger.info("Isso pode levar alguns segundos na primeira execução.")

    try:
        # Download com barra de progresso simples via callback
        def _progress_hook(block_num: int, block_size: int, total_size: int):
            downloaded = block_num * block_size
            if total_size > 0:
                percent = min(100, (downloaded / total_size) * 100)
                print(f"\r  Progresso: {percent:.1f}%", end="", flush=True)

        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH, reporthook=_progress_hook)
        print()  # Nova linha após a barra de progresso

        logger.info(f"Modelo baixado com sucesso: {MODEL_PATH}")
        return MODEL_PATH

    except Exception as e:
        # Limpar arquivo parcial se o download falhar
        if MODEL_PATH.exists():
            MODEL_PATH.unlink()
        raise RuntimeError(
            f"Falha ao baixar o modelo do MediaPipe: {e}\n"
            f"Baixe manualmente de: {MODEL_URL}\n"
            f"E coloque em: {MODEL_PATH}"
        ) from e
