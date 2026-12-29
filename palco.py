"""O texto a correr: no monitor do estúdio (espelhado) e no do operador (normal).

Palco manda (estado, ritmo e quebras de linha) e é o monitor do estúdio.
Vista repete o mesmo quadro, sem espelho, à escala do ecrã do operador.
"""
from bisect import bisect_right

from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QImage, QPainter, QPen, QTextCharFormat, QTextLayout,
                         QSurfaceFormat, QTextOption)
from PyQt6.QtOpenGLWidgets import QOpenGLWidget

from prototipo import AJUDA, Teleponto

# Píxeis tapados em cada lado, medidos no vidro do estúdio da ESECTV.
AREA = {"esq": 180, "dir": 200, "cima": 0, "baixo": 0}
SEM_CORTE = {"esq": 0, "dir": 0, "cima": 0, "baixo": 0}
AJUDA_ALUNOS = ("Barra de espaço: andar/parar\n↑ ↓: velocidade (abaixo de zero anda para trás)\n"
                "+ −: letra    ← →: margens\nPgUp PgDn: recuar/avançar    Início: princípio\n"
                "D: medições    H: esta ajuda    Esc: sair")
AJUDA_CALIBRAR = ("CALIBRAR O VIDRO: a moldura amarela tem de se ver toda.\n\n"
                  "← →  lado esquerdo          Shift + ← →  lado direito\n"
                  "↑ ↓  topo                          Shift + ↑ ↓  fundo\n"
                  "R: repor o ecrã inteiro       M V: espelho       Esc: guardar e sair")


class Palco(Teleponto):
    fechado = pyqtSignal()

    def __init__(self, paragrafos, definicoes, cursor=None, area=None, calibrar=False, tecnico=False):
        super().__init__("")
        self.setWindowTitle("PontoESEC")
        self.paragrafos = paragrafos      # listas de (texto, formato)
        self.familia = definicoes["letra"]
        self.cor = QColor(definicoes["cor"])
        self.tamanho = definicoes["tamanho"]
        self.margem = definicoes["margem"]
        self.velocidade = definicoes["velocidade"]
        self.espelho_h = definicoes["espelho_h"]
        self.espelho_v = definicoes["espelho_v"]
        self.ajuda = self.medicoes = False
        self.cursor_inicial = cursor      # (parágrafo, posição) ou None
        self.vista = None                 # ecrã do operador, se houver
        self.topos, self.imagens = [], {}
        self.area = dict(AREA, **(area or {}))
        self.calibrar = calibrar
        self.tecnico = tecnico or calibrar
        self.contagem = 3
        self.temporizador = QTimer(self, interval=1000)
        self.temporizador.timeout.connect(self.contar)

    def definicoes(self):
        """Valores que podem ter sido mudados durante a apresentação."""
        valores = {"tamanho": self.tamanho, "margem": self.margem,
                   "espelho_h": self.espelho_h, "espelho_v": self.espelho_v}
        if self.velocidade > 0:           # parado ou para trás não se guarda
            valores["velocidade"] = self.velocidade
        return valores

    def iniciar(self):
        if self.calibrar:
            self.contagem = 0             # calibrar faz-se com o texto parado
            self.update()
        else:
            self.temporizador.start()

    def zona(self):
        """O retângulo do ecrã do estúdio que se vê no vidro."""
        a = self.area
        return QRectF(a["esq"], a["cima"],
                      max(400, self.width() - a["esq"] - a["dir"]),
                      max(300, self.height() - a["cima"] - a["baixo"]))

    def contar(self):
        self.contagem -= 1
        if self.contagem <= 0:
            self.temporizador.stop()
            self.a_andar = True
            self.limpar_medicoes()
            self.relogio.start()
        self.update()

    def fonte(self):
        f = QFont(self.familia)
        f.setPixelSize(self.tamanho)
        f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        return f

    def compor(self):
        largura = max(200, self.zona().width() - 2 * self.margem)
        opcao = QTextOption()
        opcao.setWrapMode(QTextOption.WrapMode.WordWrap)
        fonte = self.fonte()
        self.linhas, self.por_paragrafo, y = [], {}, 0.0
        for n, trocos in enumerate(self.paragrafos):
            texto = "".join(t for t, _ in trocos)
            if not texto.strip():
                y += self.tamanho * 0.8
                continue
            layout = QTextLayout(texto, fonte)
            layout.setTextOption(opcao)
            layout.setCacheEnabled(True)
            formatos, inicio = [], 0
            for parte, f in trocos:
                formato = QTextCharFormat()
                if f.get("b"):
                    formato.setFontWeight(QFont.Weight.Bold)
                if f.get("i"):
                    formato.setFontItalic(True)
                if f.get("u"):
                    formato.setFontUnderline(True)
                if f.get("cor"):
                    formato.setForeground(QColor(f["cor"]))
                intervalo = QTextLayout.FormatRange()
                intervalo.start, intervalo.length = inicio, len(parte.encode("utf-16-le")) // 2
                intervalo.format = formato
                formatos.append(intervalo)
                inicio += intervalo.length
            layout.setFormats(formatos)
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
            self.por_paragrafo[n] = (layout, topo)
            for i in range(layout.lineCount()):
                self.linhas.append((topo + layout.lineAt(i).y(), layout, i))
        self.altura = y
        self.topos = [linha[0] for linha in self.linhas]
        self.imagens = {}                 # linha -> imagem já desenhada

    def imagem(self, n):
        """A linha n desenhada uma só vez; nos quadros seguintes só se desloca.

        Voltar a desenhar letras grandes em cada quadro (e espelhadas) era
        demasiado para a placa gráfica do iMac.
        """
        img = self.imagens.get(n)
        if img is None:
            _, layout, i = self.linhas[n]
            folga = self.tamanho // 2     # para itálicos que saem da linha
            largura = int(self.zona().width() - 2 * self.margem) + 2 * folga
            img = QImage(max(1, largura), int(self.tamanho * 1.35),
                         QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            p.setPen(self.cor)
            layout.draw(p, QPointF(folga, -layout.lineAt(i).y()), [],
                        QRectF(img.rect()))
            p.end()
            if len(self.imagens) >= 40:   # deitar fora a mais antiga
                del self.imagens[next(iter(self.imagens))]
            self.imagens[n] = img
        return img

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.cursor_inicial:
            paragrafo, pos = self.cursor_inicial
            seguintes = [n for n in self.por_paragrafo if n >= paragrafo]
            if seguintes:
                n = min(seguintes)
                layout, topo = self.por_paragrafo[n]
                linha = layout.lineForTextPosition(pos if n == paragrafo else 0)
                self.posicao = topo + (linha.y() if linha.isValid() else 0)

    def desenhar_texto(self, p, h):
        zona = self.zona()
        guia = zona.top() + zona.height() * 0.35
        p.save()
        p.setClipRect(zona)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        passo = self.tamanho * 1.35
        x = zona.left() + self.margem - self.tamanho // 2
        primeira = bisect_right(self.topos, self.posicao + zona.top() - guia - passo)
        for n in range(primeira, len(self.linhas)):
            y = guia + self.topos[n] - self.posicao
            if y > zona.bottom():
                if n + 1 < len(self.linhas):
                    self.imagem(n)        # preparar a seguinte antes de entrar
                break
            p.drawImage(QPointF(x, y), self.imagem(n))
        p.fillRect(QRectF(zona.left(), guia + self.tamanho * 0.4,
                          self.margem * 0.6, 8), QColor("#FF6600"))
        p.restore()

    def desenhar_conteudo(self, p):
        """O que o apresentador e o operador veem, nas medidas do estúdio."""
        w, h, zona = self.width(), self.height(), self.zona()
        if self.grelha:
            self.desenhar_grelha(p, w, h)
        else:
            self.desenhar_texto(p, h)
        if self.calibrar:
            p.setPen(QPen(QColor("#FFD54A"), 8))
            p.drawRect(zona.adjusted(4, 4, -4, -4))
        if self.contagem > 0:
            f = QFont(self.familia)
            f.setPixelSize(60)
            p.setFont(f)
            p.setPen(QColor("#FF5252"))
            p.drawText(QRectF(zona.left(), zona.top(), zona.width(), 90),
                       Qt.AlignmentFlag.AlignCenter, str(self.contagem))

    def desenhar_avisos(self, p, h, w):
        """Ajuda e medições: só para o operador, nunca espelhadas."""
        pequena = QFont("DejaVu Sans")
        pequena.setPixelSize(18)
        p.setFont(pequena)
        if self.medicoes and self.quadros:
            p.fillRect(0, h - 30, w, 30, QColor(0, 0, 0, 200))
            p.setPen(QColor("#7CFC00"))
            p.drawText(10, h - 9,
                       f"{self.quadros / self.soma:.1f} fps   falhas: {self.falhas}"
                       f"   pior: {self.pior * 1000:.0f} ms"
                       f"   estúdio: {self.width()}x{self.height()}"
                       f"   vel: {self.velocidade}   letra: {self.tamanho}")
        if self.calibrar:
            caixa = QRectF(20, h - 200, 800, 160)
            p.fillRect(caixa, QColor(30, 30, 30, 235))
            p.setPen(QColor("#FFD54A"))
            p.drawText(caixa.adjusted(15, 15, -15, -15),
                       AJUDA_CALIBRAR + "\n" + "   ".join(
                           f"{k}: {v}" for k, v in self.area.items()))
        if self.ajuda:
            caixa = QRectF(20, 20, 800, 160)
            p.fillRect(caixa, QColor(30, 30, 30, 235))
            p.setPen(QColor("#FFD54A"))
            p.drawText(caixa.adjusted(15, 15, -15, -15),
                       AJUDA if self.tecnico else AJUDA_ALUNOS)

    def paintGL(self):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.fillRect(0, 0, w, h, Qt.GlobalColor.black)
        p.save()
        p.translate(w if self.espelho_h else 0, h if self.espelho_v else 0)
        p.scale(-1 if self.espelho_h else 1, -1 if self.espelho_v else 1)
        self.desenhar_conteudo(p)
        p.restore()
        if self.vista is None:
            self.desenhar_avisos(p, h, w)
        p.end()
        if self.vista is not None:
            self.vista.update()

    def keyPressEvent(self, ev):
        k = ev.key()
        if ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return                        # o guião só se muda no editor
        if k == Qt.Key.Key_F:
            return                        # os dois ecrãs ficam sempre inteiros
        if not self.tecnico and k in (Qt.Key.Key_C, Qt.Key.Key_M,
                                      Qt.Key.Key_V, Qt.Key.Key_G):
            return                        # o estúdio só se mexe no modo técnico
        if k == Qt.Key.Key_C:
            self.calibrar = not self.calibrar
            self.a_andar = False
            self.contagem = 0
            self.temporizador.stop()
            self.update()
            return
        if self.calibrar and self.ajustar_area(ev):
            return
        if k == Qt.Key.Key_Space and self.contagem > 0:
            self.contagem = 0             # salta a contagem e arranca já
            self.temporizador.stop()
        self.cursor_inicial = None
        super().keyPressEvent(ev)

    def ajustar_area(self, ev):
        K = Qt.Key
        shift = bool(ev.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        k = ev.key()
        if k == K.Key_R:
            self.area = dict(AREA)
        elif k in (K.Key_Left, K.Key_Right):
            # A seta move a linha para onde aponta.
            passo = 10 if k == K.Key_Right else -10
            lado, passo = ("dir", -passo) if shift else ("esq", passo)
            self.mover(lado, passo, self.width() - 400)
        elif k in (K.Key_Up, K.Key_Down):
            passo = 10 if k == K.Key_Down else -10
            lado, passo = ("baixo", -passo) if shift else ("cima", passo)
            self.mover(lado, passo, self.height() - 300)
        else:
            return k == K.Key_Space       # o texto não anda enquanto se calibra
        fracao = self.posicao / self.altura if self.altura else 0
        self.compor()
        self.posicao = fracao * self.altura
        self.update()
        return True

    def mover(self, lado, passo, soma_maxima):
        oposto = {"esq": "dir", "dir": "esq", "cima": "baixo", "baixo": "cima"}[lado]
        maximo = max(0, soma_maxima - self.area[oposto])
        self.area[lado] = min(maximo, max(0, self.area[lado] + passo))

    def closeEvent(self, ev):
        self.a_andar = False
        self.temporizador.stop()
        self.fechado.emit()
        if self.vista is not None:
            vista, self.vista = self.vista, None
            vista.close()
        super().closeEvent(ev)


class Vista(QOpenGLWidget):
    """Ecrã do operador: o mesmo quadro do estúdio, sem espelho."""

    def __init__(self, palco):
        super().__init__()
        self.palco = palco
        palco.vista = self
        self.setWindowTitle("PontoESEC (régie)")
        # Só o estúdio espera pelo monitor; esperar duas vezes atrasava a rolagem.
        formato = QSurfaceFormat()
        formato.setSwapInterval(0)
        self.setFormat(formato)

    def paintGL(self):
        palco = self.palco
        zona = (QRectF(0, 0, palco.width(), palco.height())
                if palco.calibrar or palco.grelha else palco.zona())
        w, h = zona.width(), zona.height()
        escala = min(self.width() / w, self.height() / h)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.fillRect(0, 0, self.width(), self.height(), Qt.GlobalColor.black)
        p.save()
        p.translate((self.width() - w * escala) / 2, (self.height() - h * escala) / 2)
        p.scale(escala, escala)
        p.translate(-zona.left(), -zona.top())
        p.setClipRect(zona)
        palco.desenhar_conteudo(p)
        p.restore()
        palco.desenhar_avisos(p, self.height(), self.width())
        p.end()

    def keyPressEvent(self, ev):
        self.palco.keyPressEvent(ev)

    def closeEvent(self, ev):
        if self.palco.vista is self:
            self.palco.vista = None
            self.palco.close()
        super().closeEvent(ev)
