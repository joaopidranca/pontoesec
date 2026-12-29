#!/bin/bash
# No Mint: instala o Qt se faltar, põe o monitor do estúdio a 1680x1050 e abre o teleponto.
cd "$(dirname "$0")"
python3 -c 'from PyQt6.QtOpenGLWidgets import QOpenGLWidget' 2>/dev/null ||
    { sudo apt update && sudo apt install -y python3-pyqt6; } || exit 1

SAIDA=DisplayPort-0
if xrandr | grep -q "^$SAIDA connected"; then
    xrandr --newmode 1680x1050_60 146.25 1680 1784 1960 2240 1050 1053 1059 1089 -hsync +vsync 2>/dev/null
    xrandr --addmode $SAIDA 1680x1050_60 2>/dev/null
    PRINCIPAL=$(xrandr | awk '/ connected primary/{print $1; exit}')
    xrandr --output $SAIDA --mode 1680x1050_60 ${PRINCIPAL:+--right-of $PRINCIPAL}
    sleep 2
fi
python3 teleponto.py "$@"
