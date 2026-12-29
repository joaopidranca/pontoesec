#!/usr/bin/env python3
"""Teleponto: editor de guiões. O botão Disparar abre o texto no monitor do estúdio.

Uso: python3 teleponto.py [guiao.ponto|guiao.docx|guiao.txt]
"""
import json
import re
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QMimeData
from PyQt6.QtGui import (QAction, QColor, QFont, QFontDatabase, QIcon, QKeySequence, QPainter,
                         QSurfaceFormat, QTextCharFormat, QTextCursor,
                         QTextDocument)
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
                             QHBoxLayout, QInputDialog, QLabel, QMainWindow,
                             QMessageBox, QPushButton, QSpinBox, QTextEdit,
                             QVBoxLayout, QWidget)

from ajuda import mostrar_ajuda
from docx_simples import ler_docx
from palco import AREA, SEM_CORTE, Palco, Vista
from prototipo import EXEMPLO

PASTA = Path.home() / "Teleponto" / "guioes"
CONFIG = Path.home() / ".config" / "teleponto" / "predefinicoes.json"
# O espelho depende do vidro do estúdio, não do guião: guarda-se à parte.
CONFIG_ESPELHO = CONFIG.with_name("espelho.json")
ESPELHO = {"espelho_h": True, "espelho_v": False}
CONFIG_AREA = CONFIG.with_name("area.json")     # zona visível no vidro
MIME = "application/x-teleponto"
MARCA = re.compile(r"<!--teleponto:(\{.*?\})-->", re.S)

BASE = {"letra": "DejaVu Sans", "tamanho": 96, "cor": "#ffffff", "margem": 100,
        "velocidade": 90}
PREDEFINICOES = {"Estúdio": dict(BASE),
                 "Letra grande": dict(BASE, tamanho=112, velocidade=100),
                 "Amarelo": dict(BASE, cor="#ffe14a")}
CORES = [("Branco", "#ffffff"), ("Amarelo", "#ffe14a"), ("Verde", "#6dff6d"),
         ("Azul", "#62d2ff"), ("Vermelho", "#ff6b6b")]


def paragrafos_de(doc):
    """Do documento só interessam o texto, negrito, itálico, sublinhado e cor."""
    resultado = []
    bloco = doc.begin()
    while bloco.isValid():
        trocos = []
        it = bloco.begin()
        while not it.atEnd():
            frag = it.fragment()
            f = frag.charFormat()
            formato = {}
            if f.fontWeight() >= QFont.Weight.DemiBold:
                formato["b"] = True
            if f.fontItalic():
                formato["i"] = True
            if f.fontUnderline():
                formato["u"] = True
            if f.foreground().style() != Qt.BrushStyle.NoBrush:
                formato["cor"] = f.foreground().color().name()
            texto = frag.text().replace("\ufffc", "")     # imagens
            if texto:
                trocos.append((texto, formato))
            it += 1
        resultado.append(trocos)
        bloco = bloco.next()
    return resultado


def inserir(cursor, paragrafos, com_cor=True):
    cursor.beginEditBlock()
    for n, trocos in enumerate(paragrafos):
        if n:
            cursor.insertBlock()
        for texto, f in trocos:
            formato = QTextCharFormat()
            if f.get("b"):
                formato.setFontWeight(QFont.Weight.Bold)
            if f.get("i"):
                formato.setFontItalic(True)
            if f.get("u"):
                formato.setFontUnderline(True)
            if com_cor and f.get("cor"):
                formato.setForeground(QColor(f["cor"]))
            cursor.insertText(texto, formato)
    cursor.endEditBlock()


def ler_texto(caminho):
    dados = Path(caminho).read_bytes()
    if dados.startswith((b"\xff\xfe", b"\xfe\xff")):
        return dados.decode("utf-16")
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252", errors="replace")   # Bloco de Notas antigo


def ler_guiao(caminho):
    """Devolve (parágrafos, definições guardadas ou None)."""
    caminho = Path(caminho)
    tipo = caminho.suffix.lower()
    if tipo == ".docx":
        return ler_docx(caminho), None
    texto = ler_texto(caminho)
    if tipo in (".ponto", ".html", ".htm"):
        marca = MARCA.search(texto)
        doc = QTextDocument()
        doc.setHtml(texto)
        return paragrafos_de(doc), json.loads(marca.group(1)) if marca else None
    if tipo == ".txt":
        return [[(linha, {})] if linha else [] for linha in texto.splitlines()], None
    raise ValueError("Só abro .ponto, .html (antigos), .docx e .txt.")


class Editor(QTextEdit):
    """Colar de fora mantém negrito, itálico e sublinhado; ignora o resto."""

    def __init__(self):
        super().__init__()
        self.textChanged.connect(self.viewport().update)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if not self.document().isEmpty():
            return
        # Desenhado à parte para o itálico não passar para o que se escreve.
        p = QPainter(self.viewport())
        fonte = self.document().defaultFont()
        fonte.setItalic(True)
        p.setFont(fonte)
        p.setPen(QColor(255, 255, 255, 100))
        margem = int(self.document().documentMargin())
        p.drawText(self.viewport().rect().adjusted(margem + 4, margem, -margem, -margem),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                   "Escrever ou colar aqui texto...")
        p.end()

    def createMimeDataFromSelection(self):
        dados = super().createMimeDataFromSelection()
        dados.setData(MIME, b"1")
        return dados

    def canInsertFromMimeData(self, dados):
        return dados.hasText() or dados.hasHtml()

    def insertFromMimeData(self, dados: QMimeData):
        if dados.hasHtml():
            doc = QTextDocument()
            doc.setHtml(dados.html())
            inserir(self.textCursor(), paragrafos_de(doc), com_cor=dados.hasFormat(MIME))
        elif dados.hasText():
            self.textCursor().insertText(dados.text(), QTextCharFormat())
        self.ensureCursorVisible()


class Janela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ficheiro = None
        self.palco = None
        self.predefinicoes = dict(PREDEFINICOES)
        try:
            self.predefinicoes.update(json.loads(CONFIG.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        self.definicoes = dict(BASE)
        self.espelho = dict(ESPELHO)
        try:
            self.espelho.update(json.loads(CONFIG_ESPELHO.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        self.area = dict(AREA)
        try:
            self.area.update(json.loads(CONFIG_AREA.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        self.editor = Editor()
        self.resize(1200, 800)

        central = QWidget()
        coluna = QVBoxLayout(central)
        for linha in (self.barra_documento(), self.barra_guiao(), self.barra_selecao()):
            coluna.addLayout(linha)
        coluna.addWidget(self.editor, 1)
        coluna.addWidget(self.painel_tecnico())
        coluna.addLayout(self.barra_disparar())
        self.setCentralWidget(central)

        familias = QFontDatabase.families()
        if BASE["letra"] not in familias:
            self.definicoes["letra"] = next(
                (f for f in ("Helvetica", "Arial") if f in familias), familias[0])
        self.mostrar_definicoes()
        self.editor.document().setModified(False)
        self.editor.document().modificationChanged.connect(self.atualizar_titulo)
        self.atualizar_titulo()

    # ---------- construção ----------
    def botao(self, texto, accao, atalho=None):
        b = QPushButton(texto)
        b.clicked.connect(lambda _=False: accao())
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)    # não perder a seleção
        if atalho:
            a = QAction(self)
            a.setShortcut(QKeySequence(atalho))
            a.triggered.connect(lambda _=False: accao())
            self.addAction(a)
        return b

    def barra_documento(self):
        linha = QHBoxLayout()
        for texto, accao, atalho in (
                ("Novo", self.novo, QKeySequence.StandardKey.New),
                ("Abrir…", self.abrir, QKeySequence.StandardKey.Open),
                ("Guardar", self.guardar, QKeySequence.StandardKey.Save),
                ("Guardar como…", self.guardar_como, QKeySequence.StandardKey.SaveAs),
                ("Anular", self.editor.undo, None),
                ("Refazer", self.editor.redo, None)):
            linha.addWidget(self.botao(texto, accao, atalho))
        linha.addStretch()
        linha.addWidget(QLabel("Predefinição:"))
        self.combo_pre = QComboBox()
        self.combo_pre.addItems(self.predefinicoes)
        self.combo_pre.textActivated.connect(self.aplicar_predefinicao)
        linha.addWidget(self.combo_pre)
        linha.addWidget(self.botao("Guardar predefinição…", self.guardar_predefinicao))
        linha.addSpacing(20)
        ajuda = self.botao("?  AJUDA", lambda: mostrar_ajuda(self), "F1")
        ajuda.setStyleSheet("background:#ff6600; color:white; font-weight:bold;"
                            "font-size:18px; padding:8px 20px; border-radius:6px;")
        linha.addWidget(ajuda)
        return linha

    def numero(self, linha, nome, minimo, maximo, passo):
        linha.addWidget(QLabel(nome))
        caixa = QSpinBox()
        caixa.setRange(minimo, maximo)
        caixa.setSingleStep(passo)
        caixa.valueChanged.connect(self.definicoes_mudaram)
        linha.addWidget(caixa)
        return caixa

    def barra_guiao(self):
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Guião todo — Letra:"))
        self.combo_letra = QComboBox()
        self.combo_letra.addItems(QFontDatabase.families())
        self.combo_letra.currentTextChanged.connect(self.definicoes_mudaram)
        linha.addWidget(self.combo_letra)
        self.tamanho = self.numero(linha, "Tamanho:", 24, 200, 4)
        linha.addWidget(QLabel("Cor:"))
        self.combo_cor = QComboBox()
        for nome, cor in CORES:
            self.combo_cor.addItem(nome, cor)
        self.combo_cor.currentIndexChanged.connect(self.definicoes_mudaram)
        linha.addWidget(self.combo_cor)
        self.margem = self.numero(linha, "Margens:", 0, 700, 20)
        self.velocidade = self.numero(linha, "Velocidade:", 10, 600, 10)
        linha.addStretch()
        return linha

    def barra_selecao(self):
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Texto selecionado:"))
        for texto, chave, atalho in (("Negrito", "b", "Ctrl+B"),
                                     ("Itálico", "i", "Ctrl+I"),
                                     ("Sublinhado", "u", "Ctrl+U")):
            b = self.botao(texto, lambda c=chave: self.alternar(c), atalho)
            fonte = b.font()              # o botão mostra o que faz
            fonte.setBold(chave == "b")
            fonte.setItalic(chave == "i")
            fonte.setUnderline(chave == "u")
            b.setFont(fonte)
            linha.addWidget(b)
        for nome, cor in CORES:
            b = self.botao(nome, lambda c=cor: self.pintar(c))
            b.setStyleSheet(f"background:{cor}; color:black; padding:3px 10px;")
            linha.addWidget(b)
        linha.addWidget(self.botao("Limpar formatação", self.limpar))
        linha.addStretch()
        return linha

    def painel_tecnico(self):
        """Definições do estúdio, escondidas dos alunos (Ctrl+Shift+E)."""
        self.tecnico = QWidget()
        linha = QHBoxLayout(self.tecnico)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.addWidget(QLabel("MODO TÉCNICO — Espelho:"))
        self.espelho_h = QCheckBox("↔")
        self.espelho_v = QCheckBox("↕")
        for caixa in (self.espelho_h, self.espelho_v):
            caixa.toggled.connect(self.espelho_mudou)
            linha.addWidget(caixa)
        linha.addWidget(QLabel("Monitor do estúdio:"))
        self.combo_ecra = QComboBox()
        for n, e in enumerate(QApplication.screens()):
            g = e.geometry()
            self.combo_ecra.addItem(f"{n + 1}: {e.name()} {g.width()}x{g.height()}")
        ecras = QApplication.screens()
        principal = QApplication.primaryScreen()
        estudio = next((n for n, e in enumerate(ecras) if e.name().startswith("DisplayPort")),
                       next((n for n, e in enumerate(ecras) if e != principal),
                            len(ecras) - 1))
        self.combo_ecra.setCurrentIndex(estudio)
        linha.addWidget(self.combo_ecra)
        linha.addWidget(self.botao("Calibrar vidro", lambda: self.disparar(calibrar=True)))
        linha.addStretch()
        self.tecnico.hide()
        atalho = QAction(self)
        atalho.setShortcut(QKeySequence("Ctrl+Shift+E"))
        atalho.triggered.connect(
            lambda _=False: self.tecnico.setVisible(self.tecnico.isHidden()))
        self.addAction(atalho)
        return self.tecnico

    def barra_disparar(self):
        linha = QHBoxLayout()
        self.do_cursor = QCheckBox("Começar onde está o cursor")
        linha.addWidget(self.do_cursor)
        linha.addStretch()
        linha.addWidget(QLabel("No monitor: Barra de espaço pára · ↑↓ velocidade · Esc volta"))
        d = self.botao("▶  Disparar", self.disparar, "F5")
        d.setStyleSheet("background:#c62828; color:white; font-weight:bold;"
                        "font-size:20px; padding:10px 30px;")
        linha.addWidget(d)
        return linha

    # ---------- definições ----------
    def mostrar_definicoes(self):
        d = self.definicoes
        campos = (self.combo_letra, self.tamanho, self.combo_cor, self.margem,
                  self.velocidade, self.espelho_h, self.espelho_v)
        for c in campos:
            c.blockSignals(True)
        self.combo_letra.setCurrentText(d["letra"])
        self.tamanho.setValue(d["tamanho"])
        self.combo_cor.setCurrentIndex(max(0, self.combo_cor.findData(d["cor"])))
        self.margem.setValue(d["margem"])
        self.velocidade.setValue(d["velocidade"])
        self.espelho_h.setChecked(self.espelho["espelho_h"])
        self.espelho_v.setChecked(self.espelho["espelho_v"])
        for c in campos:
            c.blockSignals(False)
        self.pintar_editor()

    def pintar_editor(self):
        # O editor usa um tamanho fixo e confortável; o tamanho escolhido é o do monitor.
        letra = self.definicoes["letra"].replace('"', "")
        self.editor.setStyleSheet(
            f'QTextEdit {{ background:#101010; color:{self.definicoes["cor"]};'
            f' font-family:"{letra}"; font-size:22px; }}')

    def definicoes_mudaram(self, *_):
        self.definicoes = {
            "letra": self.combo_letra.currentText(), "tamanho": self.tamanho.value(),
            "cor": self.combo_cor.currentData(), "margem": self.margem.value(),
            "velocidade": self.velocidade.value()}
        self.pintar_editor()
        self.editor.document().setModified(True)

    def espelho_mudou(self, *_):
        self.espelho = {"espelho_h": self.espelho_h.isChecked(),
                        "espelho_v": self.espelho_v.isChecked()}
        try:
            CONFIG_ESPELHO.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_ESPELHO.write_text(json.dumps(self.espelho), encoding="utf-8")
        except OSError:
            pass                        # vale na mesma até fechar o programa

    def aplicar_predefinicao(self, nome):
        letra = self.definicoes["letra"]
        guardada = self.predefinicoes[nome]
        novas = {k: guardada.get(k, v) for k, v in BASE.items()}
        if novas["letra"] not in QFontDatabase.families():
            novas["letra"] = letra
        self.definicoes = novas
        self.mostrar_definicoes()
        self.editor.document().setModified(True)

    def guardar_predefinicao(self):
        nome, ok = QInputDialog.getText(self, "Predefinição", "Nome:")
        nome = nome.strip()
        if not ok or not nome:
            return
        if nome in PREDEFINICOES:
            QMessageBox.information(self, "Predefinição", "Escolhe outro nome.")
            return
        self.predefinicoes[nome] = dict(self.definicoes)
        proprias = {k: v for k, v in self.predefinicoes.items() if k not in PREDEFINICOES}
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(proprias, ensure_ascii=False, indent=1),
                          encoding="utf-8")
        if self.combo_pre.findText(nome) < 0:
            self.combo_pre.addItem(nome)
        self.combo_pre.setCurrentText(nome)

    # ---------- formatação da seleção ----------
    def alternar(self, chave):
        atual = self.editor.currentCharFormat()
        f = QTextCharFormat()
        if chave == "b":
            f.setFontWeight(QFont.Weight.Normal if atual.fontWeight() >= QFont.Weight.DemiBold
                            else QFont.Weight.Bold)
        elif chave == "i":
            f.setFontItalic(not atual.fontItalic())
        else:
            f.setFontUnderline(not atual.fontUnderline())
        self.editor.mergeCurrentCharFormat(f)

    def pintar(self, cor):
        f = QTextCharFormat()
        f.setForeground(QColor(cor))
        self.editor.mergeCurrentCharFormat(f)

    def limpar(self):
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            cursor.setCharFormat(QTextCharFormat())
        self.editor.setCurrentCharFormat(QTextCharFormat())

    # ---------- ficheiros ----------
    def atualizar_titulo(self, *_):
        nome = self.ficheiro.name if self.ficheiro else "guião novo"
        marca = " •  (por guardar)" if self.editor.document().isModified() else ""
        self.setWindowTitle(f"PontoESEC — {nome}{marca}")

    def posso_descartar(self):
        if not self.editor.document().isModified() or not self.editor.toPlainText().strip():
            return True
        B = QMessageBox.StandardButton
        r = QMessageBox.question(self, "PontoESEC", "Guardar as alterações ao guião?",
                                 B.Save | B.Discard | B.Cancel, B.Save)
        if r == B.Save:
            return self.guardar()
        return r == B.Discard

    def novo(self):
        if not self.posso_descartar():
            return
        self.editor.clear()
        self.editor.setCurrentCharFormat(QTextCharFormat())
        self.ficheiro = None
        self.editor.document().setModified(False)
        self.atualizar_titulo()

    def abrir(self, caminho=None):
        if not self.posso_descartar():
            return
        if caminho is None:
            PASTA.mkdir(parents=True, exist_ok=True)
            caminho, _ = QFileDialog.getOpenFileName(
                self, "Abrir guião", str(PASTA), "Guiões (*.ponto *.html *.htm *.docx *.txt)")
        if not caminho:
            return
        try:
            paragrafos, definicoes = ler_guiao(caminho)
        except Exception as erro:       # ficheiro estragado ou de outro tipo
            QMessageBox.warning(self, "Não consegui abrir", str(erro))
            return
        self.editor.clear()
        inserir(QTextCursor(self.editor.document()), paragrafos)
        self.editor.document().clearUndoRedoStacks()
        self.editor.moveCursor(QTextCursor.MoveOperation.Start)
        if definicoes:
            self.definicoes = {k: definicoes.get(k, v) for k, v in BASE.items()}
            self.mostrar_definicoes()
        # Um ficheiro importado não é reescrito: o Guardar pede um .ponto novo.
        caminho = Path(caminho)
        self.ficheiro = caminho if caminho.suffix.lower() == ".ponto" else None
        self.sugestao = caminho.stem
        self.editor.document().setModified(False)
        self.atualizar_titulo()

    def guardar(self):
        if self.ficheiro is None:
            return self.guardar_como()
        return self.escrever(self.ficheiro)

    def guardar_como(self):
        PASTA.mkdir(parents=True, exist_ok=True)
        inicial = PASTA / f"{getattr(self, 'sugestao', 'guião')}.ponto"
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Guardar guião", str(self.ficheiro or inicial), "Guião (*.ponto)")
        if not caminho:
            return False
        caminho = Path(caminho)
        if caminho.suffix.lower() != ".ponto":
            caminho = caminho.with_name(caminho.name + ".ponto")
        return self.escrever(caminho)

    def escrever(self, caminho):
        dados = json.dumps(self.definicoes, ensure_ascii=False)
        temporario = caminho.with_name(caminho.name + ".tmp")
        try:
            temporario.write_text(self.editor.document().toHtml()
                                  + f"\n<!--teleponto:{dados}-->\n", encoding="utf-8")
            temporario.replace(caminho)     # nunca deixa um guião a meio
        except OSError as erro:
            QMessageBox.warning(self, "Não consegui guardar", str(erro))
            return False
        self.ficheiro = caminho
        self.editor.document().setModified(False)
        self.atualizar_titulo()
        return True

    # ---------- apresentação ----------
    def disparar(self, calibrar=False):
        vazio = not self.editor.toPlainText().strip()
        if self.palco or (vazio and not calibrar):
            return
        cursor = None
        if self.do_cursor.isChecked():
            c = self.editor.textCursor()
            cursor = (c.blockNumber(), c.positionInBlock())
        ecras = QApplication.screens()
        n = min(self.combo_ecra.currentIndex(), len(ecras) - 1)
        regie = next((e for i, e in enumerate(ecras) if i != n), None)
        espelho = dict(self.espelho)
        if regie is None:                       # um só ecrã: ensaio, sem espelho
            espelho = {"espelho_h": False, "espelho_v": False}
        self.um_ecra = regie is None
        paragrafos = ([[(t, {})] for t in EXEMPLO.splitlines()] if vazio
                      else paragrafos_de(self.editor.document()))
        self.palco = Palco(paragrafos, dict(self.definicoes, **espelho), cursor,
                           area=SEM_CORTE if self.um_ecra else self.area,
                           calibrar=calibrar, tecnico=not self.tecnico.isHidden())
        self.palco.fechado.connect(self.palco_fechado)
        janelas = [(self.palco, ecras[n])]
        if regie is not None:
            janelas.append((Vista(self.palco), regie))
        for janela, ecra in janelas:
            janela.setCursor(Qt.CursorShape.BlankCursor)
            janela.setGeometry(ecra.geometry())
            janela.showFullScreen()
        operador = janelas[-1][0]               # as teclas ficam na régie
        operador.activateWindow()
        operador.setFocus()
        self.hide()
        self.palco.iniciar()

    def palco_fechado(self):
        novas = self.palco.definicoes()
        espelho = {k: novas.pop(k) for k in ESPELHO}
        if not self.um_ecra and self.palco.area != self.area:
            self.area = dict(self.palco.area)
            try:
                CONFIG_AREA.parent.mkdir(parents=True, exist_ok=True)
                CONFIG_AREA.write_text(json.dumps(self.area), encoding="utf-8")
            except OSError:
                pass
        self.palco.deleteLater()
        if self.palco.vista is not None:
            self.palco.vista.deleteLater()
        self.palco = None
        self.showMaximized()
        if not self.um_ecra and espelho != self.espelho:
            self.espelho_h.setChecked(espelho["espelho_h"])
            self.espelho_v.setChecked(espelho["espelho_v"])
        if any(self.definicoes[k] != v for k, v in novas.items()):
            self.definicoes.update(novas)
            self.mostrar_definicoes()
            self.editor.document().setModified(True)
        self.activateWindow()
        self.editor.setFocus()

    def closeEvent(self, ev):
        if self.posso_descartar():
            if self.palco:
                self.palco.close()
            ev.accept()
        else:
            ev.ignore()


def main():
    formato = QSurfaceFormat()
    formato.setSwapInterval(1)
    QSurfaceFormat.setDefaultFormat(formato)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("PontoESEC")
    app.setDesktopFileName("pontoesec")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icone.svg"))))
    janela = Janela()
    janela.showMaximized()
    if len(sys.argv) > 1:
        janela.abrir(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
