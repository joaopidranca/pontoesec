#!/bin/bash
# Instala o PontoESEC para todas as contas. Correr numa conta de administrador.
ORIGEM="$(cd "$(dirname "$0")" && pwd)"
RAIZ="${PONTO_RAIZ:-}"                 # só usado em ensaios
DESTINO="$RAIZ/opt/pontoesec"
PARTILHA="$RAIZ/usr/share"

falhou() { echo; echo "A instalação falhou: $1"; read -r -p "Carrega em Enter para fechar."; exit 1; }

echo "A palavra-passe pedida é a da tua conta (não a do Wi-Fi)."
sudo -v || falhou "esta conta não é de administrador ou a palavra-passe está errada."

if ! python3 -c 'from PyQt6.QtOpenGLWidgets import QOpenGLWidget' 2>/dev/null; then
    echo "A instalar o que falta (precisa de internet)..."
    sudo apt update && sudo apt install -y python3-pyqt6 || falhou "não consegui instalar o Qt. Há Wi-Fi?"
fi

sudo mkdir -p "$DESTINO" "$PARTILHA/applications" "$PARTILHA/mime/packages" \
    "$PARTILHA/icons/hicolor/scalable/mimetypes" "$RAIZ/etc/xdg/autostart" || falhou "não consegui criar as pastas."
sudo cp "$ORIGEM"/*.py "$ORIGEM"/arrancar.sh "$ORIGEM"/atalho.sh "$ORIGEM"/icone.svg \
    "$ORIGEM"/icone-guiao.svg "$ORIGEM"/logo.png "$DESTINO"/ || falhou "não consegui copiar os ficheiros."
sudo chmod -R a+rX "$DESTINO"

sudo tee "$PARTILHA/applications/pontoesec.desktop" >/dev/null <<FIM
[Desktop Entry]
Type=Application
Name=PontoESEC
Comment=Teleponto do estúdio
Exec=bash "$DESTINO/arrancar.sh" %f
Icon=$DESTINO/icone.svg
Terminal=false
Categories=AudioVideo;
MimeType=application/x-pontoesec;
FIM

sudo tee "$RAIZ/etc/xdg/autostart/pontoesec-atalho.desktop" >/dev/null <<FIM
[Desktop Entry]
Type=Application
Name=Ícone do PontoESEC
Exec=bash "$DESTINO/atalho.sh"
Terminal=false
NoDisplay=true
FIM

# Os guiões .ponto ganham ícone próprio e abrem com duplo clique.
sudo tee "$PARTILHA/mime/packages/pontoesec.xml" >/dev/null <<FIM
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-pontoesec">
    <comment>Guião PontoESEC</comment>
    <glob pattern="*.ponto" weight="80"/>
  </mime-type>
</mime-info>
FIM
sudo cp "$ORIGEM/icone-guiao.svg" "$PARTILHA/icons/hicolor/scalable/mimetypes/application-x-pontoesec.svg"
# Os temas do Mint têm uma folha genérica que passa à frente: o nosso vai para junto dela.
find -L "$PARTILHA/icons" -name 'application-x-generic.*' 2>/dev/null | while read -r generico; do
    sudo cp "$ORIGEM/icone-guiao.svg" "$(dirname "$generico")/application-x-pontoesec.svg"
done
for tema in "$PARTILHA"/icons/*/; do
    [ -f "$tema/index.theme" ] && sudo gtk-update-icon-cache -q -f "$tema" 2>/dev/null
done
sudo update-mime-database "$PARTILHA/mime" || echo "Aviso: os ficheiros .ponto podem não abrir com duplo clique."
sudo update-desktop-database -q "$PARTILHA/applications"

# Retirar a instalação antiga, só desta conta, que passaria à frente da nova.
rm -rf "$HOME/.local/share/pontoesec"
rm -f "$HOME/.local/share/applications/pontoesec.desktop" "$HOME/.local/share/mime/packages/pontoesec.xml"
[ -d "$HOME/.local/share/icons" ] && find "$HOME/.local/share/icons" -name 'application-x-pontoesec.svg' -delete
[ -d "$HOME/.local/share/mime" ] && update-mime-database "$HOME/.local/share/mime" 2>/dev/null

bash "$DESTINO/atalho.sh"
xfdesktop --reload >/dev/null 2>&1
thunar -q >/dev/null 2>&1

echo "PontoESEC instalado para todas as contas."
echo "Nas outras contas, o ícone aparece quando iniciarem sessão."
setsid -f bash "$DESTINO/arrancar.sh" >/dev/null 2>&1
sleep 3
