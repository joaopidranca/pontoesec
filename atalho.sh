#!/bin/bash
# Corre em cada início de sessão: põe o ícone do PontoESEC no ambiente de trabalho da conta.
ORIGEM="${PONTO_RAIZ:-}/usr/share/applications/pontoesec.desktop"
[ -f "$ORIGEM" ] || exit 0
xdg-user-dirs-update >/dev/null 2>&1
SECRETARIA="$(xdg-user-dir DESKTOP 2>/dev/null)"
SECRETARIA="${SECRETARIA:-$HOME/Desktop}"
ICONE="$SECRETARIA/PontoESEC.desktop"
mkdir -p "$SECRETARIA"
cp "$ORIGEM" "$ICONE" && chmod +x "$ICONE"
# O Xfce só abre sem avisos os ícones marcados como de confiança.
gio set -t string "$ICONE" metadata::xfce-exe-checksum \
    "$(sha256sum "$ICONE" | cut -d' ' -f1)" 2>/dev/null
exit 0
