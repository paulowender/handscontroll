# HandsControll — Controle Gestual para Desktop

Sistema de controle gestual via webcam em tempo real, usando visão computacional para mapear gestos da mão em comandos do mouse e do sistema operacional.

## Contexto Técnico

- **MediaPipe Tasks API** (nova API): usa `HandLandmarker` com modelo `.task` — substitui o legado `mp.solutions.hands`.
- **PyAutoGUI** será usado para controle do mouse (simplicidade + funcionalidade completa). Suporte X11, com aviso para Wayland.
- **Modelo**: `hand_landmarker.task` (float16) — download automático na primeira execução.

---

## User Review Required

> [!IMPORTANT]
> **Display Protocol (Wayland vs X11):** PyAutoGUI funciona plenamente em X11. Em Wayland, o controle de mouse pode falhar silenciosamente. O script verificará `$XDG_SESSION_TYPE` e alertará o usuário. **Confirme se está usando X11 ou Wayland.**

> [!WARNING]
> **Permissões:** No Linux, `scrot` e `python3-xlib` podem ser necessários. Em alguns ambientes, `sudo` pode ser requerido para acesso a `/dev/input`. O script verificará isso automaticamente.

> [!IMPORTANT]
> **Webcam padrão:** O sistema usará o device index `0` por padrão. Se você tiver múltiplas câmeras, confirme o índice desejado.

---

## Arquitetura (Clean Architecture + SOLID)

```mermaid
graph TB
    subgraph "Presentation Layer"
        MAIN["main.py<br/>Entry Point & Video Loop"]
        OVERLAY["overlay.py<br/>Debug Overlay & HUD"]
    end

    subgraph "Application Layer (Use Cases)"
        GESTURE_ENGINE["gesture_engine.py<br/>Orquestra detecção → gestos → ações"]
    end

    subgraph "Domain Layer (Core Business)"
        HAND_STATE["hand_state.py<br/>Dataclass: posições, estados"]
        GESTURE_BASE["gestures/base.py<br/>ABC Gesture Interface"]
        GESTURE_CLICK["gestures/click_drag.py"]
        GESTURE_PINCH["gestures/pinch_zoom.py"]
        GESTURE_VOLUME["gestures/volume_rotate.py"]
        GESTURE_TAP["gestures/air_tap.py"]
    end

    subgraph "Infrastructure Layer"
        CAMERA["camera.py<br/>Captura OpenCV (Thread)"]
        DETECTOR["detector.py<br/>MediaPipe HandLandmarker"]
        HID["hid_controller.py<br/>PyAutoGUI Abstraction"]
        SMOOTHER["smoother.py<br/>EMA Filter"]
        CONFIG["config.py<br/>Configurações centralizadas"]
        MODEL_DL["model_downloader.py<br/>Download auto do .task"]
    end

    MAIN --> GESTURE_ENGINE
    MAIN --> OVERLAY
    GESTURE_ENGINE --> DETECTOR
    GESTURE_ENGINE --> CAMERA
    GESTURE_ENGINE --> HID
    GESTURE_ENGINE --> SMOOTHER
    GESTURE_ENGINE --> GESTURE_BASE
    GESTURE_BASE --> GESTURE_CLICK
    GESTURE_BASE --> GESTURE_PINCH
    GESTURE_BASE --> GESTURE_VOLUME
    GESTURE_BASE --> GESTURE_TAP
    DETECTOR --> MODEL_DL
    GESTURE_ENGINE --> HAND_STATE
    GESTURE_ENGINE --> CONFIG
```

### Princípios Aplicados

| Princípio | Aplicação |
|:---|:---|
| **S** — Single Responsibility | Cada módulo faz uma coisa: `camera.py` captura, `detector.py` detecta, `smoother.py` suaviza |
| **O** — Open/Closed | Novos gestos herdam de `BaseGesture` sem alterar o engine |
| **L** — Liskov Substitution | Todo gesto implementa a mesma interface, substituível sem quebrar |
| **I** — Interface Segregation | `BaseGesture` define apenas `detect()` e `get_action()` — mínimo necessário |
| **D** — Dependency Inversion | `GestureEngine` depende de abstrações (`BaseGesture`, `BaseHID`), não de implementações concretas |

---

## Proposed Changes

### Estrutura de Diretórios

```
handscontroll/
├── venv/                         # Virtual environment (não versionado)
├── models/                       # Modelos .task (download automático)
│   └── hand_landmarker.task
├── src/
│   ├── __init__.py
│   ├── main.py                   # Entry point + video loop
│   ├── config.py                 # Configurações centralizadas
│   ├── infrastructure/
│   │   ├── __init__.py
│   │   ├── camera.py             # Captura em thread separada
│   │   ├── detector.py           # MediaPipe HandLandmarker wrapper
│   │   ├── hid_controller.py     # Abstração PyAutoGUI
│   │   ├── smoother.py           # EMA (Exponential Moving Average)
│   │   └── model_downloader.py   # Download automático do modelo
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── hand_state.py         # Dataclasses de estado da mão
│   │   └── gestures/
│   │       ├── __init__.py
│   │       ├── base.py           # ABC — Interface de gesto
│   │       ├── click_drag.py     # Mão aberta/fechada → click/drag
│   │       ├── pinch_zoom.py     # Pinça → zoom
│   │       ├── volume_rotate.py  # Rotação polegar-indicador → volume
│   │       └── air_tap.py        # Toque no eixo Z → play/pause
│   └── application/
│       ├── __init__.py
│       ├── gesture_engine.py     # Orquestrador principal
│       └── overlay.py            # Debug overlay no frame
├── requirements.txt
├── setup.sh                      # Script de setup automático
├── .gitignore
└── README.md
```

---

### Infrastructure Layer

#### [NEW] [config.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/config.py)
- Constantes centralizadas: resolução câmera, FPS alvo, limiares de gesto
- Caminhos de modelo, thresholds de detecção
- Configuração de suavização (EMA alpha)

#### [NEW] [camera.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/camera.py)
- Captura em **thread separada** (reduz latência do loop principal)
- `ThreadedCamera` com `start()`, `read()`, `release()`
- Configura resolução e FPS via OpenCV

#### [NEW] [detector.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/detector.py)
- Wrapper para `mediapipe.tasks.python.vision.HandLandmarker`
- Modo `LIVE_STREAM` com callback assíncrono
- Extrai 21 landmarks normalizados + handedness

#### [NEW] [hid_controller.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/hid_controller.py)
- Abstração sobre PyAutoGUI: `move()`, `mouse_down()`, `mouse_up()`, `click()`, `scroll()`
- Mapeamento coordenadas normalizadas → coordenadas de tela
- Inversão horizontal (efeito espelho da câmera)

#### [NEW] [smoother.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/smoother.py)
- **Exponential Moving Average (EMA)** para suavização do cursor
- `alpha` configurável (default: 0.3 — mais suave)
- Método `smooth(x, y) → (smoothed_x, smoothed_y)`

#### [NEW] [model_downloader.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/infrastructure/model_downloader.py)
- Verifica existência do `hand_landmarker.task` em `models/`
- Download automático via `urllib` do Google Storage
- URL: `https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task`

---

### Domain Layer

#### [NEW] [hand_state.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/hand_state.py)
- `@dataclass HandState`: landmarks, fingertips, palm_center, is_open, is_closed
- Métodos utilitários: `distance_between()`, `angle_between()`, `is_finger_extended()`
- Calcula estados derivados a partir dos 21 landmarks

#### [NEW] [base.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/base.py)
- `ABC BaseGesture` com métodos abstratos:
  - `detect(hand_state: HandState) → Optional[GestureAction]`
  - `name() → str`
  - `priority() → int` (para resolver conflitos entre gestos)

#### [NEW] [click_drag.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/click_drag.py)
- Detecta transição aberta → fechada = `mouseDown`
- Mão fechada + movimento = `drag`
- Detecta transição fechada → aberta = `mouseUp`
- Usa histerese para evitar flutuações acidentais

#### [NEW] [pinch_zoom.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/pinch_zoom.py)
- Distância euclidiana entre Landmark 4 (polegar) e Landmark 8 (indicador)
- Delta de distância entre frames → scroll up/down (zoom)

#### [NEW] [volume_rotate.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/volume_rotate.py)  
- Ângulo entre polegar e indicador usando `atan2`
- Delta angular entre frames → ajusta volume via `amixer` (Linux) ou teclas de mídia

#### [NEW] [air_tap.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/domain/gestures/air_tap.py)
- Monitora coordenada Z do Landmark 8 (usando world landmarks)
- Aproximação rápida → dispara Play/Pause via tecla de mídia
- Cooldown de 500ms para evitar múltiplos disparos

---

### Application Layer

#### [NEW] [gesture_engine.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/application/gesture_engine.py)
- Orquestra todo o pipeline: câmera → detector → hand_state → gestos → HID
- Registry de gestos (lista dinâmica de `BaseGesture`)
- Resolve conflitos por prioridade quando múltiplos gestos são detectados
- Loop principal com métricas de FPS

#### [NEW] [overlay.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/application/overlay.py)
- Desenha landmarks no frame (debug visual)
- Mostra FPS, gesto ativo e estado da mão
- Toggle com tecla `D` para ativar/desativar

---

### Projeto Root

#### [NEW] [main.py](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/src/main.py)
- Entry point: verifica hardware (câmera), display protocol, modelo
- Inicializa engine, registra gestos, inicia loop
- Tratamento de sinais (SIGINT = encerramento gracioso)

#### [NEW] [requirements.txt](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/requirements.txt)
```
mediapipe>=0.10.9
opencv-python>=4.8.0
pyautogui>=0.9.54
numpy>=1.24.0
```

#### [NEW] [setup.sh](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/setup.sh)
- Cria venv, instala deps, baixa modelo, verifica deps do sistema
- Checa `python3-xlib`, `scrot`, `python3-tk`

#### [NEW] [.gitignore](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/.gitignore)
```
venv/
models/*.task
__pycache__/
*.pyc
.env
```

#### [NEW] [README.md](file:///home/wender/Documentos/GitHub/WENDERTECH/handscontroll/README.md)
- Visão geral, instalação, uso, gestos suportados, roadmap

---

## Open Questions

> [!IMPORTANT]
> 1. **Protocolo de Display:** Você está usando **X11** ou **Wayland**? (`echo $XDG_SESSION_TYPE`)
> 2. **Câmera:** Usa a webcam padrão (index `0`) ou tem câmera específica?

> [!NOTE]
> 3. **Gestos de volume:** Prefere controlar via `amixer` (Linux específico) ou simular teclas de mídia (cross-platform)?
> 4. **Integração Spotify:** Quer incluir já no MVP ou deixar como módulo futuro?

---

## Verification Plan

### Automated Tests
1. `python -m pytest tests/` — Testes unitários para `smoother.py`, `hand_state.py` e gestos individuais
2. Verificação de imports e inicialização: `python -c "from src.main import main"`
3. Validação de download do modelo e checagem de hardware

### Manual Verification
1. Executar `python src/main.py` e verificar:
   - Janela com feed da câmera aparece
   - Landmarks da mão são desenhados corretamente
   - Cursor responde ao movimento do indicador
   - Click/drag com mão aberta → fechada funciona
   - Overlay de debug mostra FPS e gesto ativo
2. Gravar um vídeo de demonstração via browser tool

---

## Roadmap Futuro

| Fase | Feature | Descrição |
|:---|:---|:---|
| v1.1 | **Multi-gesto simultâneo** | Suporte a duas mãos com funções diferentes |
| v1.2 | **Configuração por YAML** | Arquivo de config para remapear gestos |
| v1.3 | **Integração Spotify** | `subprocess.run(["spotify", ...])` via gesto |
| v1.4 | **GUI de configuração** | Tkinter ou PyQt para ajustes visuais |
| v2.0 | **Machine Learning customizado** | Treinar modelo próprio para gestos específicos |
