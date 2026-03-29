"""
gesture_engine.py — Orquestrador principal do pipeline de gestos.

Coordena todo o fluxo: câmera → detector → hand_state → gestos → HID.
Implementa o padrão Strategy para gestos e resolve conflitos por prioridade
quando múltiplos gestos são detectados simultaneamente.

Princípio de Dependency Inversion: o engine depende de abstrações
(BaseGesture, interfaces da câmera e detector), não de implementações.
"""

import logging
import time
from typing import Optional

from src.config import AppConfig
from src.domain.hand_state import HandState
from src.domain.gestures.base import BaseGesture, GestureAction, ActionType
from src.infrastructure.camera import ThreadedCamera
from src.infrastructure.detector import HandDetector, DetectionResult
from src.infrastructure.hid_controller import HIDController
from src.infrastructure.smoother import ExponentialMovingAverage

logger = logging.getLogger(__name__)


class GestureEngine:
    """
    Orquestrador do pipeline de controle gestual.

    Responsabilidades:
    - Gerenciar o ciclo de vida dos componentes (câmera, detector, HID)
    - Manter um registry de gestos (extensível via register_gesture)
    - Processar cada frame: detecção → estado → gestos → ações
    - Resolver conflitos entre gestos por prioridade
    - Calcular métricas de performance (FPS)
    """

    def __init__(self, config: AppConfig):
        self._config = config
        self._camera: Optional[ThreadedCamera] = None
        self._detector: Optional[HandDetector] = None
        self._hid: Optional[HIDController] = None
        self._smoother: Optional[ExponentialMovingAverage] = None

        # Registry de gestos (ordenado por prioridade na execução)
        self._gestures: list[BaseGesture] = []

        # Métricas de performance
        self._fps: float = 0.0
        self._frame_times: list[float] = []
        self._fps_window_size = 30  # Média de FPS sobre os últimos N frames

        # Estado atual
        self._current_hand_state: Optional[HandState] = None
        self._active_gesture_name: str = ""
        self._frames_without_hand: int = 0
        self._max_frames_without_hand = 10  # Resetar após N frames sem mão

    def initialize(self) -> "GestureEngine":
        """
        Inicializa todos os componentes do sistema.

        Returns:
            Self para encadeamento.
        """
        logger.info("Inicializando GestureEngine...")

        # Inicializar câmera
        self._camera = ThreadedCamera(self._config.camera)
        self._camera.start()

        # Inicializar detector
        self._detector = HandDetector(self._config.detector)
        self._detector.initialize()

        # Inicializar HID controller
        self._hid = HIDController()

        # Inicializar smoother
        self._smoother = ExponentialMovingAverage(self._config.smoother)

        logger.info(
            f"GestureEngine inicializado. "
            f"{len(self._gestures)} gesto(s) registrado(s)."
        )
        return self

    def register_gesture(self, gesture: BaseGesture) -> "GestureEngine":
        """
        Registra um novo gesto no engine.

        Os gestos são processados na ordem de registro, mas
        conflitos são resolvidos por prioridade.

        Args:
            gesture: Instância de BaseGesture a registrar.

        Returns:
            Self para encadeamento.
        """
        self._gestures.append(gesture)
        # Ordenar por prioridade (maior primeiro) para processamento eficiente
        self._gestures.sort(key=lambda g: g.priority, reverse=True)
        logger.info(f"Gesto registrado: '{gesture.name}' (prioridade {gesture.priority})")
        return self

    def process_frame(self, frame) -> list[HandState]:
        """
        Processa um único frame e executa ações de gestos.

        Pipeline:
        1. Enviar frame para detecção assíncrona
        2. Obter resultados (múltiplas mãos)
        3. Converter para lista de HandState
        4. Processar gestos e resolver conflitos
        5. Executar a ação vencedora via HID

        Args:
            frame: Frame OpenCV (BGR numpy array).

        Returns:
            Lista de HandState (para uso pelo overlay). Pode ser vazia.
        """
        # ── Atualizar métricas de FPS ──
        current_time = time.time()
        self._frame_times.append(current_time)
        if len(self._frame_times) > self._fps_window_size:
            self._frame_times.pop(0)
        if len(self._frame_times) >= 2:
            elapsed = self._frame_times[-1] - self._frame_times[0]
            self._fps = (len(self._frame_times) - 1) / elapsed if elapsed > 0 else 0

        # ── Enviar frame para detecção ──
        self._detector.detect_async(frame)

        # ── Obter resultados de todas as mãos ──
        results = self._detector.latest_results

        if not results:
            self._frames_without_hand += 1
            if self._frames_without_hand >= self._max_frames_without_hand:
                self._reset_all_gestures()
                if self._hid.is_mouse_down:
                    self._hid.mouse_up()
                self._smoother.reset()
            self._current_hand_states = []
            self._active_gesture_name = ""
            return []

        # ── Converter DetectionResults para lista de HandState ──
        self._frames_without_hand = 0
        hand_states = []
        for result in results:
            hand_states.append(HandState(
                landmarks=result.landmarks,
                world_landmarks=result.world_landmarks,
                handedness=result.handedness,
                timestamp_ms=result.timestamp_ms,
            ))
        self._current_hand_states = hand_states

        # ── Botão de pânico: mão fechada (punho) = ignorar tudo ──
        # Se a mão principal está fechada, pausar todo o controle.
        # Funciona como um "dead man's switch" — sistema só opera
        # quando a mão está em posição ativa (aberta ou pinça).
        primary = hand_states[0]
        if primary.is_closed:
            if self._hid.is_mouse_down:
                self._hid.mouse_up()
            self._reset_all_gestures()
            self._smoother.reset()
            self._active_gesture_name = "✊ PAUSADO"
            return hand_states

        # ── Processar gestos e resolver conflitos ──
        best_action = self._evaluate_gestures(hand_states)

        if best_action is not None:
            self._execute_action(best_action)
            self._active_gesture_name = best_action.gesture_name
        else:
            self._active_gesture_name = ""

        return hand_states

    def _evaluate_gestures(self, hand_states: list[HandState]) -> Optional[GestureAction]:
        """
        Avalia todos os gestos registrados e retorna a ação de maior prioridade.

        Os gestos já estão ordenados por prioridade (maior primeiro).
        O primeiro gesto que retornar uma ação "vence".

        Exceção: ações MOUSE_MOVE são tratadas separadamente — o gesto
        de maior prioridade que retornar MOUSE_MOVE controla o cursor,
        mas ações pontuais (SCROLL, PLAY_PAUSE, etc.) têm preferência.
        """
        move_action: Optional[GestureAction] = None
        event_action: Optional[GestureAction] = None

        for gesture in self._gestures:
            action = gesture.detect(hand_states)
            if action is None:
                continue

            # Separar ações de movimento (contínuas) de eventos (pontuais)
            if action.action_type == ActionType.MOUSE_MOVE:
                if move_action is None:
                    move_action = action
            else:
                # Eventos pontuais têm preferência
                if event_action is None:
                    event_action = action

        # Preferir evento pontual sobre movimento
        return event_action if event_action is not None else move_action

    def _execute_action(self, action: GestureAction):
        """
        Executa uma ação de gesto via HID controller.

        Aplica suavização EMA nas coordenadas de mouse antes
        de mover o cursor para eliminar jittering.
        """
        if action.action_type == ActionType.MOUSE_MOVE:
            # Suavizar coordenadas
            smooth_x, smooth_y = self._smoother.smooth(action.x, action.y)
            # Converter para coordenadas de tela (com espelho)
            screen_x, screen_y = self._hid.normalized_to_screen(smooth_x, smooth_y)
            self._hid.move_to(screen_x, screen_y)

        elif action.action_type == ActionType.MOUSE_DOWN:
            smooth_x, smooth_y = self._smoother.smooth(action.x, action.y)
            screen_x, screen_y = self._hid.normalized_to_screen(smooth_x, smooth_y)
            self._hid.move_to(screen_x, screen_y)
            self._hid.mouse_down()

        elif action.action_type == ActionType.MOUSE_UP:
            self._hid.mouse_up()

        elif action.action_type == ActionType.MOUSE_CLICK:
            self._hid.click()

        elif action.action_type == ActionType.MOUSE_DOUBLE_CLICK:
            self._hid.click()
            self._hid.click()

        elif action.action_type == ActionType.MOUSE_RIGHT_CLICK:
            self._hid.click("right")

        elif action.action_type == ActionType.SCROLL:
            self._hid.scroll(action.scroll_amount)

        elif action.action_type == ActionType.VOLUME_UP:
            self._hid.adjust_volume("up")

        elif action.action_type == ActionType.VOLUME_DOWN:
            self._hid.adjust_volume("down")

        elif action.action_type == ActionType.PLAY_PAUSE:
            self._hid.toggle_play_pause()

        elif action.action_type == ActionType.KEY_PRESS:
            self._hid.press_key(action.key)
            
        elif action.action_type == ActionType.SHOW_DESKTOP:
            # Win + D
            self._hid.execute_shortcut(["cmd", "d"])
            
        elif action.action_type == ActionType.SWITCH_WINDOW_NEXT:
            # Alt + Tab
            self._hid.execute_shortcut(["alt", "tab"])
            
        elif action.action_type == ActionType.SWITCH_WINDOW_PREV:
            # Alt + Shift + Tab
            self._hid.execute_shortcut(["alt", "shift", "tab"])
            
        elif action.action_type == ActionType.CLOSE_WINDOW:
            # Alt + F4
            self._hid.execute_shortcut(["alt", "f4"])
            
        elif action.action_type == ActionType.CAROUSEL_HOLD:
            # Pressiona e segura ALT
            self._hid.hold_key("alt")
            
        elif action.action_type == ActionType.CAROUSEL_TAB:
            # Pressiona e solta TAB (enquanto ALT está segurado)
            self._hid.press_key("tab")
            
        elif action.action_type == ActionType.CAROUSEL_SHIFT_TAB:
            # Pressiona e solta Shift+Tab
            self._hid.execute_shortcut(["shift", "tab"])
            
        elif action.action_type == ActionType.CAROUSEL_RELEASE:
            # Solta o ALT pra efetivar a troca
            self._hid.release_key("alt")

    def _reset_all_gestures(self):
        """Reseta o estado interno de todos os gestos registrados."""
        for gesture in self._gestures:
            gesture.reset()

    # ── Propriedades para acesso externo (overlay, main) ──

    @property
    def fps(self) -> float:
        return self._fps

    @property
    def active_gesture_name(self) -> str:
        return self._active_gesture_name

    @property
    def current_hand_states(self) -> list[HandState]:
        return self._current_hand_states if hasattr(self, '_current_hand_states') else []

    @property
    def smoother(self) -> ExponentialMovingAverage:
        return self._smoother

    def shutdown(self):
        """Encerra todos os componentes de forma ordenada."""
        logger.info("Encerrando GestureEngine...")

        # Garantir que mouse seja solto e modificadores soltos
        if self._hid:
            if self._hid.is_mouse_down:
                self._hid.mouse_up()
            self._hid.reset_modifiers()

        if self._detector:
            self._detector.close()
        if self._camera:
            self._camera.release()

        logger.info("GestureEngine encerrado com sucesso.")
