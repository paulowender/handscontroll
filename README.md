# 🖐️ HandsControll — Controle Gestual por Webcam

Sistema de controle gestual para desktop que utiliza visão computacional para interagir com o sistema operacional via movimentos das mãos, capturados pela webcam em tempo real.

## 🎯 Funcionalidades

| Gesto | Ação | Detalhes |
|:------|:-----|:---------|
| 🖐️ **Mão aberta** | Mover cursor | A ponta do indicador controla o cursor |
| ✊ **Fechar mão** | Click / Arrastar | Fecha = mouseDown, abre = mouseUp |
| 🤏 **Pinça** | Zoom (Scroll) | Polegar + indicador juntos = scroll |
| 🔄 **Rotação** | Volume | Girar polegar-indicador = volume ↑↓ |
| 👆 **Air Tap** | Play/Pause | Empurrar indicador para frente |

## 🛠️ Stack Tecnológica

- **Python 3.10+**
- **MediaPipe** (Google) — Detecção de landmarks da mão (21 pontos)
- **OpenCV** — Captura e processamento de vídeo
- **pynput** — Controle de mouse e teclado
- **NumPy** — Cálculos matemáticos e suavização

## 📁 Estrutura do Projeto

```
handscontroll/
├── src/
│   ├── main.py                    # Entry point
│   ├── config.py                  # Configurações centralizadas
│   ├── infrastructure/            # Camada de infraestrutura
│   │   ├── camera.py              # Captura de vídeo (thread)
│   │   ├── detector.py            # MediaPipe HandLandmarker
│   │   ├── hid_controller.py      # Controle de mouse/teclado
│   │   ├── smoother.py            # Filtro EMA (anti-jitter)
│   │   └── model_downloader.py    # Download automático do modelo
│   ├── domain/                    # Camada de domínio
│   │   ├── hand_state.py          # Estado da mão (dataclasses)
│   │   └── gestures/              # Módulos de gestos
│   │       ├── base.py            # Interface abstrata (ABC)
│   │       ├── click_drag.py      # Mão aberta/fechada
│   │       ├── pinch_zoom.py      # Pinça para zoom
│   │       ├── volume_rotate.py   # Rotação para volume
│   │       └── air_tap.py         # Toque no ar (play/pause)
│   └── application/               # Camada de aplicação
│       ├── gesture_engine.py      # Orquestrador principal
│       └── overlay.py             # Debug visual
├── models/                        # Modelos ML (download automático)
├── requirements.txt
├── setup.sh                       # Script de instalação
└── README.md
```

## 🚀 Instalação e Execução

### Pré-requisitos

- **Python 3.10+**
- **Webcam** funcional
- **Linux** (X11 recomendado) / Windows / macOS

### Setup Automático (Linux)

```bash
# Clonar o repositório
git clone https://github.com/WENDERTECH/handscontroll.git
cd handscontroll

# Executar setup (cria venv, instala deps, baixa modelo)
chmod +x setup.sh
./setup.sh
```

### Setup Manual

```bash
# 1. Criar ambiente virtual
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# 2. Instalar dependências
pip install -r requirements.txt

# 3. (Opcional) Instalar dependências de sistema (Linux)
sudo apt install python3-tk scrot xdotool

# 4. Executar
python -m src.main
```

### Primeiro Uso

Na primeira execução, o modelo MediaPipe (`hand_landmarker.task`) será **baixado automaticamente** (~5MB). Isso acontece uma única vez.

## ⌨️ Controles do Teclado

| Tecla | Ação |
|:------|:-----|
| `Q` / `ESC` | Sair |
| `D` | Ligar/desligar overlay de debug |
| `+` | Aumentar responsividade do cursor |
| `-` | Aumentar suavização do cursor |

## ⚠️ Notas Importantes

### Linux — X11 vs Wayland

O **pynput** funciona plenamente em X11 e é a biblioteca padrão utilizada neste projeto. Em sessões **Wayland**, o controle do mouse pode ser limitado ou bloqueado por restrições de segurança do protocolo.

Para verificar seu protocolo:
```bash
echo $XDG_SESSION_TYPE
```

Se retornar `wayland`, recomendamos trocar para uma sessão X11 na tela de login.

### Permissões

Em alguns ambientes Linux, pode ser necessário:
- Adicionar seu usuário ao grupo `input`: `sudo usermod -aG input $USER`
- Instalar `xdotool` para controle de janelas

## 🏗️ Arquitetura

O projeto segue **Clean Architecture** com princípios **SOLID**:

- **Single Responsibility**: Cada módulo tem uma responsabilidade única
- **Open/Closed**: Novos gestos herdam de `BaseGesture` sem alterar o engine
- **Liskov Substitution**: Todos os gestos implementam a mesma interface
- **Interface Segregation**: `BaseGesture` define apenas o mínimo necessário
- **Dependency Inversion**: O engine depende de abstrações, não de implementações

## 🗺️ Roadmap

- [ ] **v1.1** — Suporte a duas mãos simultâneas
- [ ] **v1.2** — Arquivo de configuração YAML para remapeamento de gestos
- [ ] **v1.3** — Integração com Spotify via subprocess
- [ ] **v1.4** — GUI de configuração (Tkinter/PyQt)
- [ ] **v2.0** — Modelo de ML customizado para gestos específicos
- [ ] **v2.1** — Suporte nativo a Wayland via libei/ydotool

## 📄 Licença

MIT License — Consulte o arquivo LICENSE para detalhes.
