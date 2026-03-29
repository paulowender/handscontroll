#!/usr/bin/env python3
"""
main.py — Entry point do HandsControll.

Inicializa o sistema, verifica pré-requisitos (câmera, modelo, display protocol),
registra os gestos configurados e executa o loop principal de processamento.

Uso:
    python -m src.main

Controles:
    Q     - Sair
    D     - Toggle debug overlay
    +/-   - Ajustar suavização do cursor
    ESC   - Sair
"""

import logging
import signal
import sys
import os
import threading

import cv2

from src.config import AppConfig, get_display_protocol
from src.application.gesture_engine import GestureEngine
from src.application.overlay import DebugOverlay
from src.domain.gestures.click_drag import ClickDragGesture
from src.domain.gestures.pinch_zoom import PinchZoomGesture
from src.domain.gestures.volume_rotate import VolumeRotateGesture
from src.domain.gestures.air_tap import AirTapGesture

# ============================================================
# Configuração de logging
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("HandsControll")


def check_prerequisites():
    """
    Verifica pré-requisitos do sistema antes de iniciar.

    Checa display protocol (X11/Wayland), dependências de sistema
    e emite avisos relevantes.
    """
    # Verificar display protocol
    protocol = get_display_protocol()
    if protocol == "wayland":
        logger.warning(
            "⚠️  Wayland detectado! PyAutoGUI pode não funcionar corretamente.\n"
            "   Recomendação: Use uma sessão X11 para controle de mouse confiável.\n"
            "   Para trocar: faça logout → na tela de login, selecione sessão X11."
        )
    elif protocol == "x11":
        logger.info("✅ X11 detectado — controle de mouse totalmente suportado.")
    else:
        logger.warning(
            "⚠️  Protocolo de display não identificado. "
            "O controle de mouse pode não funcionar."
        )

    # Verificar se existe display (para ambientes headless)
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        logger.error(
            "❌ Nenhum display detectado (DISPLAY/WAYLAND_DISPLAY não definidos). "
            "O sistema requer uma interface gráfica."
        )
        sys.exit(1)


from src.domain.gestures.click_drag import ClickDragGesture
from src.domain.gestures.right_click import RightClickGesture
from src.domain.gestures.scroll_gesture import ScrollGesture
from src.domain.gestures.show_desktop import ShowDesktopGesture
from src.domain.gestures.switch_window import SwitchWindowGesture
from src.domain.gestures.close_window import CloseWindowGesture

def create_engine(config: AppConfig) -> GestureEngine:
    """
    Cria e configura o GestureEngine com todos os gestos.

    Registra gestos na ordem de prioridade (processados do maior
    para o menor). O engine resolve conflitos automaticamente.
    """
    engine = GestureEngine(config)

    # Registrar gestos (ordem não importa, prioridade resolve conflitos)
    engine.register_gesture(ClickDragGesture(config.gesture))
    engine.register_gesture(RightClickGesture(config.gesture))
    engine.register_gesture(ScrollGesture(config.gesture))
    engine.register_gesture(PinchZoomGesture(config.gesture))
    engine.register_gesture(VolumeRotateGesture(config.gesture))
    engine.register_gesture(AirTapGesture(config.gesture))
    engine.register_gesture(ShowDesktopGesture(config.gesture))
    engine.register_gesture(SwitchWindowGesture(config.gesture))
    engine.register_gesture(CloseWindowGesture(config.gesture))

    return engine


def main():
    """
    Loop principal do HandsControll.

    Pipeline por frame:
    1. Capturar frame da câmera (via thread)
    2. Espelhar frame horizontalmente
    3. Processar frame no engine (detecção → gestos → ações)
    4. Desenhar overlay de debug
    5. Exibir frame na janela OpenCV
    6. Processar teclas de controle
    """
    logger.info("=" * 50)
    logger.info("🖐️  HandsControll — Controle Gestual por Webcam")
    logger.info("=" * 50)

    # ── Verificações iniciais ──
    check_prerequisites()

    # ── Configuração ──
    from src.config_loader import load_config
    config = load_config()
    engine = create_engine(config)
    overlay = DebugOverlay(config.overlay)

    def signal_handler(sig, frame):
        logger.info("\nSinal de interrupção recebido. Encerrando...")
        nonlocal running
        running = False
        try:
            if tray:
                tray.stop()
        except NameError:
            pass

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # ── Inicializar engine ──
    try:
        engine.initialize()
    except RuntimeError as e:
        logger.error(f"❌ Falha ao inicializar: {e}")
        sys.exit(1)

    # ── Variáveis de Estado ──
    is_paused = False
    running = True

    def camera_loop():
        # A janela OpenCV deve ser criada, manipulada e destruída na mesma thread (Camera Loop)!
        nonlocal is_paused, running
        was_showing = False

        try:
            while running:
                if is_paused:
                    # Economiza CPU quando pausado
                    import time
                    time.sleep(0.1)
                    continue

                frame = engine._camera.read()
                if frame is None:
                    continue
                frame = cv2.flip(frame, 1)

                hand_states = engine.process_frame(frame)

                # Desenhar overlay de debug
                if config.show_window:
                    extra_info = {
                        "Alpha": f"{engine.smoother.alpha:.2f}",
                        "Maos": f"{len(hand_states)}",
                        "Cursor": "CONGELADO" if engine.smoother.is_frozen else "ativo",
                    }
                    primary_hand = hand_states[0] if hand_states else None
                    overlay_frame = overlay.draw(
                        frame=frame.copy(),
                        hand_state=primary_hand,
                        fps=engine.fps,
                        active_gesture=engine.active_gesture_name,
                        extra_info=extra_info,
                    )
                    if len(hand_states) > 1:
                        overlay_frame = overlay.draw(
                            frame=overlay_frame,
                            hand_state=hand_states[1],
                            fps=engine.fps,
                            active_gesture=engine.active_gesture_name,
                            extra_info=None,
                        )
                    
                    if not was_showing:
                        # Criar janela (só rola na primeira vez ou quando reaberta)
                        cv2.namedWindow(config.window_title, cv2.WINDOW_NORMAL)
                        cv2.resizeWindow(config.window_title, 800, 600)
                        was_showing = True

                    cv2.imshow(config.window_title, overlay_frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord("q") or key == 27:
                        # Em vez de quebrar bruto, sinalizamos parada
                        running = False
                        try:
                            if tray: tray.stop()
                        except NameError:
                            pass
                        break
                    elif key == ord("d"):
                        overlay.toggle()
                else:
                    if was_showing:
                        cv2.destroyAllWindows()
                        was_showing = False
                    # Sem janela, não podemos dar waitKey (dar waitKey sem janela vaza memoria no backend às vezes)
                    # O loop roda empurrado pela captura síncrona do camera.read()

        except Exception as e:
            logger.error(f"Erro no loop da câmera: {e}", exc_info=True)
        finally:
            engine.shutdown()
            cv2.destroyAllWindows()
            logger.info("HandsControll (Camera Loop) encerrado.")

    # Iniciar pipeline de câmera em thread separada
    cam_thread = threading.Thread(target=camera_loop, daemon=True)
    cam_thread.start()

    logger.info("Sistema rodando em background! Procure o ícone na bandeja.")

    # ── Setup Tray App ──
    from src.application.tray_app import TrayApp

    def on_toggle_camera():
        config.show_window = not config.show_window

    def on_pause():
        nonlocal is_paused
        is_paused = not is_paused

    def on_reload():
        # Por hora, reinicia o processo
        import os
        logger.info("Recarregando app para aplicar novo config.yaml...")
        os.execv(sys.executable, ['python', '-m', 'src.main'])

    def on_quit():
        nonlocal running
        running = False
        if tray:
            tray.stop()

    tray = TrayApp(
        toggle_camera_cb=on_toggle_camera,
        is_camera_visible_cb=lambda: config.show_window,
        pause_resume_cb=on_pause,
        is_paused_cb=lambda: is_paused,
        reload_config_cb=on_reload,
        quit_cb=on_quit
    )

    try:
        tray.run()
    except KeyboardInterrupt:
        on_quit()


if __name__ == "__main__":
    main()
