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
    config = AppConfig()
    engine = create_engine(config)
    overlay = DebugOverlay(config.overlay)

    # ── Handler de sinal para encerramento gracioso ──
    def signal_handler(sig, frame):
        logger.info("\nSinal de interrupção recebido. Encerrando...")
        engine.shutdown()
        cv2.destroyAllWindows()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # ── Inicializar engine ──
    try:
        engine.initialize()
    except RuntimeError as e:
        logger.error(f"❌ Falha ao inicializar: {e}")
        sys.exit(1)

    logger.info("Sistema pronto! Mostre sua mão para a câmera.")
    logger.info("Pressione 'Q' ou ESC para sair.")

    # ── Loop principal ──
    try:
        while True:
            # 1. Capturar frame
            frame = engine._camera.read()
            if frame is None:
                continue

            # 2. Espelhar frame horizontalmente (efeito espelho natural)
            frame = cv2.flip(frame, 1)

            # 3. Processar frame (detecção + gestos + ações HID)
            hand_states = engine.process_frame(frame)

            # 4. Desenhar overlay de debug (para cada mão detectada)
            extra_info = {
                "Alpha": f"{engine.smoother.alpha:.2f}",
                "Maos": f"{len(hand_states)}",
                "Cursor": "CONGELADO" if engine.smoother.is_frozen else "ativo",
            }
            # Overlay desenha todas as mãos encontradas
            primary_hand = hand_states[0] if hand_states else None
            frame = overlay.draw(
                frame=frame,
                hand_state=primary_hand,
                fps=engine.fps,
                active_gesture=engine.active_gesture_name,
                extra_info=extra_info,
            )
            # Desenhar landmarks da segunda mão se existir
            if len(hand_states) > 1:
                frame = overlay.draw(
                    frame=frame,
                    hand_state=hand_states[1],
                    fps=engine.fps,
                    active_gesture=engine.active_gesture_name,
                    extra_info=None,
                )

            # 5. Exibir frame
            if config.show_window:
                cv2.imshow(config.window_title, frame)

            # 6. Processar teclas de controle
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q") or key == 27:  # Q ou ESC
                break
            elif key == ord("d"):
                overlay.toggle()
            elif key == ord("+") or key == ord("="):
                # Aumentar alpha (mais responsivo)
                engine.smoother.alpha = engine.smoother.alpha + 0.05
                logger.info(f"Suavização alpha: {engine.smoother.alpha:.2f}")
            elif key == ord("-"):
                # Diminuir alpha (mais suave)
                engine.smoother.alpha = engine.smoother.alpha - 0.05
                logger.info(f"Suavização alpha: {engine.smoother.alpha:.2f}")

    except Exception as e:
        logger.error(f"Erro no loop principal: {e}", exc_info=True)
    finally:
        engine.shutdown()
        cv2.destroyAllWindows()
        logger.info("HandsControll encerrado.")


if __name__ == "__main__":
    main()
