"""
config_loader.py — Carregador de configurações YAML.

Lê configurações de um arquivo config.yaml (se existir), e instanciza
AppConfig injetando os valores via kwargs. Caso não exista, cria-o
com os padrões atuais das dataclasses de src/config.py.
"""
import logging
import os
import yaml
from pathlib import Path

# Permite que yaml.safe_load leia tuplas geradas por conversões antigas
yaml.SafeLoader.add_constructor('tag:yaml.org,2002:python/tuple', lambda loader, node: tuple(loader.construct_sequence(node)))

from src.config import (
    AppConfig,
    CameraConfig,
    DetectorConfig,
    SmootherConfig,
    GestureConfig,
    OverlayConfig,
    PROJECT_ROOT
)

logger = logging.getLogger(__name__)

CONFIG_YAML_PATH = PROJECT_ROOT / "config.yaml"

def _dataclass_to_dict(obj) -> dict:
    """Converte dataclass para dicionario filtrando campos privados/injetados."""
    d = {}
    for k, v in obj.__dict__.items():
        if not k.startswith('_'):
            if isinstance(v, tuple):
                d[k] = list(v)
            else:
                d[k] = v
    return d

def export_default_config(path: Path):
    """Gera o arquivo config.yaml baseado nos valores padrão do código."""
    default_config = AppConfig()
    config_dict = {
        "show_window": default_config.show_window,
        "camera": _dataclass_to_dict(default_config.camera),
        "detector": _dataclass_to_dict(default_config.detector),
        "smoother": _dataclass_to_dict(default_config.smoother),
        "gesture": _dataclass_to_dict(default_config.gesture),
        "overlay": _dataclass_to_dict(default_config.overlay),
    }

    try:
        with open(path, "w", encoding="utf-8") as f:
            # Sort keys = False para manter ordem lógica, mas PyYAML base
            # costuma ordernar alfa. Usamos allow_unicode=True para comentários se tivessemos
            yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)
        logger.info(f"Arquivo de configurações padrão criado em: {path}")
    except Exception as e:
        logger.error(f"Erro ao criar arquivo de configurações: {e}")

def load_config() -> AppConfig:
    """Carrega config.yaml e retorna instância de AppConfig."""
    if not CONFIG_YAML_PATH.exists():
        logger.info("config.yaml não encontrado. Gerando arquivo padrão...")
        export_default_config(CONFIG_YAML_PATH)
        return AppConfig()

    try:
        with open(CONFIG_YAML_PATH, "r", encoding="utf-8") as f:
            config_dict = yaml.safe_load(f) or {}

        # Mapeando Dicionário -> Dataclasses
        camera_dict = config_dict.get("camera", {})
        detector_dict = config_dict.get("detector", {})
        smoother_dict = config_dict.get("smoother", {})
        gesture_dict = config_dict.get("gesture", {})
        overlay_dict = config_dict.get("overlay", {})

        app_config = AppConfig(
            show_window=config_dict.get("show_window", True),
            camera=CameraConfig(**camera_dict),
            detector=DetectorConfig(**detector_dict),
            smoother=SmootherConfig(**smoother_dict),
            gesture=GestureConfig(**gesture_dict),
            overlay=OverlayConfig(**overlay_dict)
        )
        logger.info(f"Configurações carregadas de v1 YAML: {CONFIG_YAML_PATH}")
        return app_config

    except Exception as e:
        logger.error(f"Erro ao carregar {CONFIG_YAML_PATH}. Usando defaults. Detalhe: {e}")
        return AppConfig()
