#!/bin/bash
# ============================================================
# setup.sh — Script de configuração do HandsControll
#
# Cria o ambiente virtual, instala dependências Python e
# verifica dependências do sistema (Linux).
# ============================================================

set -e

echo "🖐️  HandsControll — Setup"
echo "========================="

# ── Cores para output ──
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# ── Detectar diretório do script ──
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Verificar Python 3.10+ ──
echo ""
echo "Verificando Python..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
    PYTHON_MAJOR=$(echo "$PYTHON_VERSION" | cut -d'.' -f1)
    PYTHON_MINOR=$(echo "$PYTHON_VERSION" | cut -d'.' -f2)

    if [ "$PYTHON_MAJOR" -ge 3 ] && [ "$PYTHON_MINOR" -ge 10 ]; then
        echo -e "${GREEN}✅ Python $PYTHON_VERSION encontrado${NC}"
    else
        echo -e "${RED}❌ Python 3.10+ é necessário (encontrado: $PYTHON_VERSION)${NC}"
        exit 1
    fi
else
    echo -e "${RED}❌ Python3 não encontrado. Instale com: sudo apt install python3${NC}"
    exit 1
fi

# ── Verificar pip ──
if ! python3 -m pip --version &> /dev/null; then
    echo -e "${YELLOW}⚠️  pip não encontrado. Instalando...${NC}"
    python3 -m ensurepip --upgrade 2>/dev/null || {
        echo -e "${RED}❌ Não foi possível instalar pip. Execute: sudo apt install python3-pip${NC}"
        exit 1
    }
fi

# ── Criar venv ──
echo ""
echo "Criando ambiente virtual..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✅ venv criado${NC}"
else
    echo -e "${YELLOW}⚠️  venv já existe, reutilizando${NC}"
fi

# ── Ativar venv ──
source venv/bin/activate

# ── Atualizar pip dentro do venv ──
pip install --upgrade pip --quiet

# ── Instalar dependências Python ──
echo ""
echo "Instalando dependências Python..."
pip install -r requirements.txt --quiet
echo -e "${GREEN}✅ Dependências Python instaladas${NC}"

# ── Verificar dependências de sistema (Linux) ──
echo ""
echo "Verificando dependências de sistema..."

check_system_dep() {
    local pkg_name="$1"
    local install_cmd="$2"

    if dpkg -s "$pkg_name" &> /dev/null 2>&1; then
        echo -e "${GREEN}  ✅ $pkg_name${NC}"
    elif rpm -q "$pkg_name" &> /dev/null 2>&1; then
        echo -e "${GREEN}  ✅ $pkg_name${NC}"
    else
        echo -e "${YELLOW}  ⚠️  $pkg_name não encontrado. Instale com: $install_cmd${NC}"
    fi
}

if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    check_system_dep "python3-tk" "sudo apt install python3-tk"
    check_system_dep "scrot" "sudo apt install scrot"

    # Verificar xdotool (útil para PyAutoGUI no X11)
    if command -v xdotool &> /dev/null; then
        echo -e "${GREEN}  ✅ xdotool${NC}"
    else
        echo -e "${YELLOW}  ⚠️  xdotool não encontrado. Instale com: sudo apt install xdotool${NC}"
    fi
fi

# ── Verificar display protocol ──
echo ""
echo "Verificando protocolo de display..."
SESSION_TYPE="${XDG_SESSION_TYPE:-unknown}"
if [ "$SESSION_TYPE" == "x11" ]; then
    echo -e "${GREEN}✅ X11 detectado — totalmente compatível${NC}"
elif [ "$SESSION_TYPE" == "wayland" ]; then
    echo -e "${YELLOW}⚠️  Wayland detectado — controle de mouse pode ter limitações${NC}"
    echo -e "${YELLOW}   Recomendação: Use sessão X11 para plena compatibilidade${NC}"
else
    echo -e "${YELLOW}⚠️  Protocolo de display não identificado ($SESSION_TYPE)${NC}"
fi

# ── Baixar modelo MediaPipe ──
echo ""
echo "Verificando modelo MediaPipe..."
MODEL_DIR="$SCRIPT_DIR/models"
MODEL_FILE="$MODEL_DIR/hand_landmarker.task"

if [ -f "$MODEL_FILE" ]; then
    echo -e "${GREEN}✅ Modelo já baixado${NC}"
else
    echo "Baixando modelo hand_landmarker.task..."
    mkdir -p "$MODEL_DIR"
    curl -L -o "$MODEL_FILE" \
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
    echo -e "${GREEN}✅ Modelo baixado${NC}"
fi

# ── Resumo ──
echo ""
echo "================================"
echo -e "${GREEN}🎉 Setup concluído com sucesso!${NC}"
echo "================================"
echo ""
echo "Para executar o HandsControll:"
echo ""
echo "  source venv/bin/activate"
echo "  python -m src.main"
echo ""
echo "Controles:"
echo "  Q/ESC  — Sair"
echo "  D      — Toggle debug overlay"
echo "  +/-    — Ajustar suavização do cursor"
echo ""
