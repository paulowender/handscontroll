"""
tray_app.py — Integração com System Tray.

Cria um serviço de bandeja do sistema para controlar o aplicativo em 
background sem poluir o Desktop com janelas de terminal ou OpenCV o tempo todo.
"""

import logging
import threading
import sys
from typing import Callable

import pystray
from PIL import Image, ImageDraw
from pystray import MenuItem as item

logger = logging.getLogger(__name__)

class TrayApp:
    def __init__(self, 
                 toggle_camera_cb: Callable[[], None], 
                 is_camera_visible_cb: Callable[[], bool],
                 pause_resume_cb: Callable[[], None],
                 is_paused_cb: Callable[[], bool],
                 reload_config_cb: Callable[[], None],
                 quit_cb: Callable[[], None]
                 ):
        self._toggle_camera_cb = toggle_camera_cb
        self._is_camera_visible_cb = is_camera_visible_cb
        self._pause_resume_cb = pause_resume_cb
        self._is_paused_cb = is_paused_cb
        self._reload_config_cb = reload_config_cb
        self._quit_cb = quit_cb
        self.icon: pystray.Icon = None

    def _create_image(self):
        """Desenha um ícone simples Hand."""
        # 64x64 com fundo transparente
        image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        # Corpo da mão simples
        draw.rectangle((20, 24, 44, 56), fill=(0, 200, 100))
        # Dedos
        draw.rectangle((20, 12, 26, 24), fill=(0, 200, 100)) # Indicador
        draw.rectangle((28, 8, 34, 24), fill=(0, 200, 100))  # Medio
        draw.rectangle((36, 14, 42, 24), fill=(0, 200, 100)) # Anelar
        draw.rectangle((44, 20, 50, 36), fill=(0, 200, 100)) # Minimo
        draw.rectangle((8, 28, 20, 36), fill=(0, 200, 100))  # Polegar
        return image

    def _menu_action(self, icon, action):
        action()

    def run(self):
        """Executa na main thread e segura o processo."""
        menu = pystray.Menu(
            item(
                text=lambda _: "Ocultar Câmera" if self._is_camera_visible_cb() else "Mostrar Câmera",
                action=lambda: self._toggle_camera_cb()
            ),
            item(
                text=lambda _: "Retomar Controle" if self._is_paused_cb() else "Pausar Controle",
                action=lambda: self._pause_resume_cb()
            ),
            pystray.Menu.SEPARATOR,
            item('Recarregar config.yaml', action=lambda: self._reload_config_cb()),
            item('Sair', action=lambda: self._quit_cb())
        )
        
        self.icon = pystray.Icon(
            "HandsControll",
            self._create_image(),
            "HandsControll",
            menu=menu
        )
        
        logger.info("Iniciando System Tray (ícone na barra de tarefas)...")
        # setup invocado assim que a tray constrói no OS
        self.icon.run()

    def stop(self):
        """Para o tray thread safe"""
        if self.icon:
            self.icon.stop()
