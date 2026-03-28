# HandsControll — Walkthrough

## O que foi construído

Sistema completo de controle gestual para desktop via webcam, com arquitetura Clean Architecture + SOLID.

## Arquitetura

```mermaid
graph LR
    CAM[Camera Thread] --> DET[MediaPipe Detector]
    DET --> HS[HandState]
    HS --> G1[Click/Drag]
    HS --> G2[Pinch/Zoom]
    HS --> G3[Volume/Rotate]
    HS --> G4[Air Tap]
    G1 --> ENGINE[GestureEngine]
    G2 --> ENGINE
    G3 --> ENGINE
    G4 --> ENGINE
    ENGINE --> SMOOTH[EMA Smoother]
    SMOOTH --> HID[pynput HID]
    ENGINE --> OVL[Debug Overlay]
```

## Arquivos Criados (18 arquivos)

### Infrastructure
| Arquivo | Responsabilidade |
|:--------|:-----------------|
| [config.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/config.py) | Configurações centralizadas com dataclasses |
| [camera.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/camera.py) | Captura em thread separada (reduz latência) |
| [detector.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/detector.py) | MediaPipe HandLandmarker (LIVE_STREAM async) |
| [hid_controller.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/hid_controller.py) | Controle mouse/teclado via pynput |
| [smoother.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/smoother.py) | Filtro EMA anti-jitter |
| [model_downloader.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/model_downloader.py) | Download automático do modelo .task |

### Domain
| Arquivo | Responsabilidade |
|:--------|:-----------------|
| [hand_state.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/hand_state.py) | Estado da mão com 21 landmarks + geometria |
| [base.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/base.py) | ABC interface para gestos (Open/Closed) |
| [click_drag.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/click_drag.py) | Máquina de estados mão aberta/fechada |
| [pinch_zoom.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/pinch_zoom.py) | Pinça polegar-indicador → scroll |
| [volume_rotate.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/volume_rotate.py) | Rotação angular → volume |
| [air_tap.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/air_tap.py) | Velocidade eixo Z → play/pause |

### Application
| Arquivo | Responsabilidade |
|:--------|:-----------------|
| [gesture_engine.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/application/gesture_engine.py) | Orquestrador com resolução de conflitos por prioridade |
| [overlay.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/application/overlay.py) | Visualização landmarks + HUD |
| [main.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/main.py) | Entry point com verificações de pré-requisitos |

### Projeto
| Arquivo | Responsabilidade |
|:--------|:-----------------|
| [requirements.txt](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/requirements.txt) | mediapipe, opencv, pynput, numpy |
| [setup.sh](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/setup.sh) | Setup automático (venv + deps + modelo) |
| [README.md](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/README.md) | Documentação completa |

## Decisão: pynput vs PyAutoGUI

PyAutoGUI exigia `tkinter` (módulo `_tkinter` compilado) que não estava disponível no Python 3.14 instalado. Em vez de trocar a versão do Python, migrei para `pynput` que:
- Não depende de tkinter
- Tem melhor performance em loops de alta frequência
- Suporta teclas de mídia nativamente via `Key.media_*`

## Verificação

```
✅ Todos os imports OK
✅ AppConfig: camera 640x480
✅ Display: x11
✅ Smoother: (0.535, 0.535)
✅ HID: tela (2560, 2160)
✅ Coordenadas (0.5, 0.5) → (1280, 1080)
✅ Modelo: 7636KB
✅ Gestos criados: Click/Drag, Pinch/Zoom, Volume/Rotate, Air Tap
🎉 Todos os módulos verificados com sucesso!
```

## Como Executar

```bash
cd /home/wender/Documentos/GitHub/WENDERTECH/handscontroll
source venv/bin/activate
python -m src.main
```

| Tecla | Ação |
|:------|:-----|
| `Q` / `ESC` | Sair |
| `D` | Toggle debug overlay |
| `+` | Mais responsivo |
| `-` | Mais suave |
