#!/usr/bin/env python3
"""Protótipo de teleponto: testar a fluidez da rolagem e a zona visível no vidro.

Uso: python3 prototipo.py [guiao.txt] [--ecra N]
"""
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QElapsedTimer, QPointF, QRectF
from PyQt6.QtGui import (QColor, QFont, QPainter, QPen, QSurfaceFormat,
                         QTextLayout, QTextOption)
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtWidgets import QApplication

EXEMPLO = "\n\n".join([
    "Boa noite e bem-vindos a mais uma edição do programa ESECTV.",
    "Este é um texto de ensaio para verificar se a rolagem é contínua, "
    "sem saltos nem hesitações, e se as palavras ficam inteiras no vidro.",
    "Na emissão de hoje falamos de cultura, ciência e vida académica em "
    "Coimbra, com reportagens feitas pelos nossos estudantes.",
    "Ação, coração, exceção, pão, avó, três, porquê: os acentos têm de "
    "aparecer todos corretamente.",
] * 8)

AJUDA = ("Espaço: andar/parar    ↑↓: velocidade    + −: letra    ←→: margens\n"
         "PgUp PgDn: recuar/avançar    Início: voltar ao princípio\n"
         "M: espelho horizontal    V: espelho vertical    G: grelha\n"
         "Ctrl+V: colar guião    D: medições    F: ecrã inteiro\n"
         "H: esta ajuda    Esc: sair")


class Teleponto(QOpenGLWidget):
    def __init__(self, texto):
        super().__init__()
        self.setWindowTitle("Teleponto (protótipo)")
        self.texto = texto
        self.tamanho = 72          # píxeis
        self.margem = 100          # píxeis de cada lado
        self.velocidade = 90       # píxeis por segundo
        self.posicao = 0.0
        self.a_andar = False
        self.espelho_h = False
        self.espelho_v = False
        self.grelha = False
        self.medicoes = True
        self.ajuda = True
        self.linhas = []           # (layout, y)
        self.altura = 0.0
        self.relogio = QElapsedTimer()
        self.quadros = 0
        self.falhas = 0
        self.pior = 0.0
        self.soma = 0.0
        # Cada quadro mostrado pede o seguinte, ao ritmo do monitor.
        self.frameSwapped.connect(self.avancar)

    def fonte(self):
        f = QFont("DejaVu Sans")
        f.setPixelSize(self.tamanho)
        f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        return f

    def compor(self):
        """Parte o texto em linhas, só com palavras inteiras."""
        largura = max(200, self.width() - 2 * self.margem)
        opcao = QTextOption()
        opcao.setWrapMode(QTextOption.WrapMode.WordWrap)
        fonte = self.fonte()
        self.linhas, y = [], 0.0
        for paragrafo in self.texto.splitlines():
            if not paragrafo.strip():
                y += self.tamanho * 0.8
                continue
            layout = QTextLayout(paragrafo, fonte)
            layout.setTextOption(opcao)
            layout.setCacheEnabled(True)
            layout.beginLayout()
            topo = y
            while True:
                linha = layout.createLine()
                if not linha.isValid():
                    break
                linha.setLineWidth(largura)
                linha.setPosition(QPointF(0, y - topo))
                y += self.tamanho * 1.35
            layout.endLayout()
            self.linhas.append((layout, topo, y))
        self.altura = y

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.compor()

    def limpar_medicoes(self):
        self.quadros = self.falhas = 0
        self.pior = self.soma = 0.0

    def avancar(self):
        if not self.a_andar:
            return
        dt = self.relogio.nsecsElapsed() / 1e9
        self.relogio.restart()
        periodo = 1.0 / (self.screen().refreshRate() or 60.0)
        self.quadros += 1
        self.soma += dt
        self.pior = max(self.pior, dt)
        if dt > periodo * 1.5:
            self.falhas += 1
        # Velocidade negativa anda para trás; nas pontas o texto espera.
        self.posicao += self.velocidade * min(dt, 0.1)
        self.posicao = min(self.altura, max(0.0, self.posicao))
        self.update()

    def paintGL(self):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.fillRect(0, 0, w, h, Qt.GlobalColor.black)

        p.save()
        p.translate(w if self.espelho_h else 0, h if self.espelho_v else 0)
        p.scale(-1 if self.espelho_h else 1, -1 if self.espelho_v else 1)
        if self.grelha:
            self.desenhar_grelha(p, w, h)
        else:
            self.desenhar_texto(p, h)
        p.restore()

        # Ajuda e medições sem espelho, para se lerem no ecrã.
        pequena = QFont("DejaVu Sans")
        pequena.setPixelSize(18)
        p.setFont(pequena)
        if self.medicoes and self.quadros:
            txt = (f"{self.quadros / self.soma:.1f} fps   falhas: {self.falhas}"
                   f"   pior: {self.pior * 1000:.0f} ms   {w}x{h}"
                   f"   vel: {self.velocidade}   letra: {self.tamanho}")
            p.fillRect(0, h - 30, w, 30, QColor(0, 0, 0, 200))
            p.setPen(QColor("#7CFC00"))
            p.drawText(10, h - 9, txt)
        if self.ajuda:
            caixa = QRectF(20, 20, 800, 160)
            p.fillRect(caixa, QColor(30, 30, 30, 235))
            p.setPen(QColor("#FFD54A"))
            p.drawText(caixa.adjusted(15, 15, -15, -15), AJUDA)
        p.end()

    def desenhar_texto(self, p, h):
        guia = h * 0.35            # altura de leitura
        p.setPen(QColor("white"))
        for layout, topo, fundo in self.linhas:
            y = guia + topo - self.posicao
            if y > h or guia + fundo - self.posicao < 0:
                continue
            layout.draw(p, QPointF(self.margem, y))
        p.fillRect(QRectF(0, guia + self.tamanho * 0.4, self.margem * 0.6, 8),
                   QColor("#FF5252"))

    def desenhar_grelha(self, p, w, h):
        pequena = QFont("DejaVu Sans")
        pequena.setPixelSize(20)
        p.setFont(pequena)
        p.setPen(QPen(QColor("#888888"), 1))
        for x in range(0, w, 100):
            p.drawLine(x, 0, x, h)
            p.drawText(x + 4, h // 2, str(x))
        for y in range(0, h, 100):
            p.drawLine(0, y, w, y)
            p.drawText(w // 2 + 4, y + 22, str(y))
        p.setPen(QPen(QColor("#FFD54A"), 4))
        p.drawRect(2, 2, w - 4, h - 4)

    def keyPressEvent(self, ev):
        k, K = ev.key(), Qt.Key
        recompor = False
        if (ev.modifiers() & Qt.KeyboardModifier.ControlModifier) and k == K.Key_V:
            novo = QApplication.clipboard().text()
            if novo.strip():
                self.texto, self.posicao, self.a_andar = novo, 0.0, False
                recompor = True
        elif k == K.Key_Escape:
            self.close()
        elif k == K.Key_Space:
            self.a_andar = not self.a_andar
            self.ajuda = False
            if self.a_andar:
                self.limpar_medicoes()
                self.relogio.start()
        elif k == K.Key_Up:
            self.velocidade = min(600, self.velocidade + 10)
        elif k == K.Key_Down:
            self.velocidade = max(-600, self.velocidade - 10)
        elif k in (K.Key_Plus, K.Key_Equal):
            self.tamanho, recompor = min(200, self.tamanho + 4), True
        elif k == K.Key_Minus:
            self.tamanho, recompor = max(24, self.tamanho - 4), True
        elif k == K.Key_Right:
            self.margem = min(self.width() // 2 - 100, self.margem + 20)
            recompor = True
        elif k == K.Key_Left:
            self.margem, recompor = max(0, self.margem - 20), True
        elif k == K.Key_PageUp:
            self.posicao = max(0.0, self.posicao - self.height() * 0.4)
        elif k == K.Key_PageDown:
            self.posicao = min(self.altura, self.posicao + self.height() * 0.4)
        elif k == K.Key_Home:
            self.posicao = 0.0
        elif k == K.Key_M:
            self.espelho_h = not self.espelho_h
        elif k == K.Key_V:
            self.espelho_v = not self.espelho_v
        elif k == K.Key_G:
            self.grelha = not self.grelha
        elif k == K.Key_D:
            self.medicoes = not self.medicoes
        elif k == K.Key_H:
            self.ajuda = not self.ajuda
        elif k == K.Key_F:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        if recompor:
            # Manter o mesmo ponto relativo do texto.
            fracao = self.posicao / self.altura if self.altura else 0
            self.compor()
            self.posicao = fracao * self.altura
        self.update()


def main():
    args = sys.argv[1:]
    ecra = None
    if "--ecra" in args:
        i = args.index("--ecra")
        ecra = int(args[i + 1])
        del args[i:i + 2]
    texto = Path(args[0]).read_text(encoding="utf-8-sig") if args else EXEMPLO

    formato = QSurfaceFormat()
    formato.setSwapInterval(1)     # sincronizar com o monitor
    QSurfaceFormat.setDefaultFormat(formato)
    app = QApplication(sys.argv[:1])

    ecras = app.screens()
    if ecra is None:
        ecra = 1 if len(ecras) > 1 else 0
    janela = Teleponto(texto)
    janela.setGeometry(ecras[ecra].geometry())
    janela.showFullScreen()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
