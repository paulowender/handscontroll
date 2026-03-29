"""
hid_controller.py — Abstração para controle de interface humana (HID).

Usa pynput para fornecer uma interface limpa de controle do mouse e teclado,
com mapeamento de coordenadas normalizadas para coordenadas de tela
e inversão horizontal (efeito espelho da câmera).

Nota: pynput é preferido sobre PyAutoGUI por não depender de tkinter
e ter melhor performance em loops de alta frequência.
"""

import logging
import subprocess
from typing import Optional

from pynput.mouse import Controller as MouseController, Button
from pynput.keyboard import Controller as KeyboardController, Key

logger = logging.getLogger(__name__)


def _get_screen_size() -> tuple[int, int]:
    """
    Obtém o tamanho da tela via xdpyinfo ou xrandr.

    Fallback para resolução padrão se nenhum método funcionar.
    """
    # Tentar xdpyinfo (mais confiável no X11)
    try:
        output = subprocess.check_output(
            ["xdpyinfo"], stderr=subprocess.DEVNULL, text=True
        )
        for line in output.split("\n"):
            if "dimensions:" in line:
                # Formato: "dimensions:    1920x1080 pixels (...)"
                dims = line.split()[1]
                w, h = dims.split("x")
                return (int(w), int(h))
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass

    # Tentar xrandr como fallback
    try:
        output = subprocess.check_output(
            ["xrandr", "--current"], stderr=subprocess.DEVNULL, text=True
        )
        for line in output.split("\n"):
            if " connected" in line and "x" in line:
                # Procurar resolução ativa (marcada com *)
                parts = line.split()
                for part in parts:
                    if "x" in part and "+" in part:
                        res = part.split("+")[0]
                        w, h = res.split("x")
                        return (int(w), int(h))
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass

    # Fallback padrão
    logger.warning("Não foi possível detectar resolução. Usando 1920x1080 como padrão.")
    return (1920, 1080)


class HIDController:
    """
    Controlador de interface humana (teclado/mouse) via pynput.

    Responsável por:
    - Mapear coordenadas normalizadas (0-1) para coordenadas de tela
    - Aplicar inversão horizontal (espelho da câmera)
    - Executar ações de mouse (mover, clicar, arrastar)
    - Executar teclas de mídia (play/pause, volume)
    """

    def __init__(self):
        self._mouse = MouseController()
        self._keyboard = KeyboardController()

        self._screen_w, self._screen_h = _get_screen_size()
        self._mouse_down = False

        logger.info(f"HID Controller iniciado. Tela: {self._screen_w}x{self._screen_h}")

    def normalized_to_screen(
        self,
        norm_x: float,
        norm_y: float,
        mirror: bool = False,
    ) -> tuple[int, int]:
        """
        Converte coordenadas normalizadas (0-1) para coordenadas de tela.

        Aplica margem de segurança para evitar que o cursor fique
        preso nas bordas da tela.

        Args:
            norm_x: Coordenada X normalizada (0.0 a 1.0).
            norm_y: Coordenada Y normalizada (0.0 a 1.0).
            mirror: Se True, inverte o eixo X (espelho da câmera).

        Returns:
            Tuple (screen_x, screen_y) em pixels.
        """
        # Inversão horizontal para efeito espelho natural
        if mirror:
            norm_x = 1.0 - norm_x

        # Margem de segurança (5% de cada lado) para facilitar acesso às bordas
        margin = 0.05
        norm_x = (norm_x - margin) / (1.0 - 2 * margin)
        norm_y = (norm_y - margin) / (1.0 - 2 * margin)

        # Clampar entre 0 e 1
        norm_x = max(0.0, min(1.0, norm_x))
        norm_y = max(0.0, min(1.0, norm_y))

        screen_x = int(norm_x * self._screen_w)
        screen_y = int(norm_y * self._screen_h)

        return (screen_x, screen_y)

    def move_to(self, screen_x: int, screen_y: int):
        """
        Move o cursor para a posição absoluta na tela.

        Args:
            screen_x: Posição X em pixels.
            screen_y: Posição Y em pixels.
        """
        try:
            self._mouse.position = (screen_x, screen_y)
        except Exception as e:
            logger.debug(f"Erro ao mover mouse: {e}")

    def mouse_down(self, button: str = "left"):
        """
        Pressiona o botão do mouse (sem soltar).

        Args:
            button: 'left', 'right' ou 'middle'.
        """
        if not self._mouse_down:
            btn = self._resolve_button(button)
            self._mouse.press(btn)
            self._mouse_down = True
            logger.debug(f"Mouse down ({button})")

    def mouse_up(self, button: str = "left"):
        """
        Solta o botão do mouse.

        Args:
            button: 'left', 'right' ou 'middle'.
        """
        if self._mouse_down:
            btn = self._resolve_button(button)
            self._mouse.release(btn)
            self._mouse_down = False
            logger.debug(f"Mouse up ({button})")

    def click(self, button: str = "left"):
        """Clique simples."""
        btn = self._resolve_button(button)
        self._mouse.click(btn)

    def scroll(self, amount: int):
        """
        Scroll vertical.

        Args:
            amount: Positivo = scroll para cima, negativo = scroll para baixo.
        """
        self._mouse.scroll(0, amount)

    def press_key(self, key: str):
        """
        Pressiona uma tecla simples.
        Suporta teclas especiais de mídia e teclas normais.
        """
        try:
            key_obj = self._resolve_key(key)
            self._keyboard.press(key_obj)
            self._keyboard.release(key_obj)
            logger.debug(f"Tecla pressionada: {key}")
        except Exception as e:
            logger.warning(f"Erro ao pressionar tecla '{key}': {e}")

    def execute_shortcut(self, keys: list[str]):
        """
        Executa um atalho de teclado composto (ex: ['cmd', 'd']).
        Pressiona as teclas na ordem especificada e as libera na ordem inversa.
        """
        try:
            # Resolver todas as strings para KeyboardController keys
            key_objs = [self._resolve_key(k) for k in keys]
            
            # Press order
            for k in key_objs:
                self._keyboard.press(k)
            
            # Release reverse
            for k in reversed(key_objs):
                self._keyboard.release(k)
                
            logger.debug(f"Atalho acionado: {keys}")
        except Exception as e:
            logger.warning(f"Erro ao executar atalho {keys}: {e}")

    def hold_key(self, key: str):
        """Prende logicamente uma tecla (ex: 'alt')."""
        try:
            k = self._resolve_key(key)
            self._keyboard.press(k)
        except Exception as e:
            logger.warning(f"Erro ao prender tecla {key}: {e}")

    def release_key(self, key: str):
        """Solta logicamente uma tecla presa (ex: 'alt')."""
        try:
            k = self._resolve_key(key)
            self._keyboard.release(k)
        except Exception as e:
            logger.warning(f"Erro ao soltar tecla {key}: {e}")

    def reset_modifiers(self):
        """Libera chaves críticas (Alt, Shift, Ctrl, Cmd) presas se o sistema abortar."""
        try:
            for mod in ["alt", "shift", "ctrl", "cmd"]:
                self.release_key(mod)
        except Exception:
            pass

    def adjust_volume(self, direction: str):
        """
        Ajusta volume do sistema.

        Args:
            direction: 'up' ou 'down'.
        """
        if direction == "up":
            self.press_key("volumeup")
        elif direction == "down":
            self.press_key("volumedown")

    def toggle_play_pause(self):
        """Alterna play/pause via tecla de mídia."""
        self.press_key("playpause")

    @staticmethod
    def _resolve_button(button: str) -> Button:
        """Mapeia string de botão para enum pynput."""
        buttons = {
            "left": Button.left,
            "right": Button.right,
            "middle": Button.middle,
        }
        return buttons.get(button, Button.left)

    @staticmethod
    def _resolve_key(key: str):
        """
        Mapeia string de tecla para objeto pynput.

        Suporta teclas de mídia e teclas especiais.
        """
        media_keys = {
            "playpause": Key.media_play_pause,
            "volumeup": Key.media_volume_up,
            "volumedown": Key.media_volume_down,
            "mute": Key.media_volume_mute,
            "next": Key.media_next,
            "previous": Key.media_previous,
        }

        if key in media_keys:
            return media_keys[key]

        # Tentar como tecla especial do pynput
        try:
            return getattr(Key, key)
        except AttributeError:
            pass

        # Retornar como caractere
        return key

    @property
    def is_mouse_down(self) -> bool:
        """Retorna se o mouse está pressionado."""
        return self._mouse_down

    @property
    def screen_size(self) -> tuple[int, int]:
        """Retorna dimensões da tela (largura, altura)."""
        return (self._screen_w, self._screen_h)
