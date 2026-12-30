"""Manual de instruções que abre com o botão "?"."""
from pathlib import Path

VERSAO = "v1.1.6"    # X.Y.Z, ver README.md

from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

MANUAL = """
<h1>Como usar o PontoESEC</h1>

<h2>1. Preparar o guião</h2>
<ul>
<li>Escrever na caixa preta, ou colar texto do Google Docs ou do Word
    (<b>Ctrl + V</b>).</li>
<li>Para um ficheiro Word (.docx) ou de texto (.txt), usar <b>Abrir…</b></li>
<li>Para destacar nomes ou indicações, selecionar o texto com o rato e carregar em
    <b>Negrito</b>, <i>Itálico</i>, <u>Sublinhado</u> ou numa cor.</li>
<li>Se o texto ficar estranho, escolher <b>Estúdio</b> em <b>Predefinição</b>.</li>
</ul>

<h2>2. Guardar</h2>
<p>Carregar em <b>Guardar</b> (<b>Ctrl + S</b>) e dar um nome ao ficheiro.
Para continuar mais tarde, fazer duplo clique no ficheiro (termina em\n<b>.ponto</b>) ou usar <b>Abrir…</b></p>

<h2>3. Pôr no ar</h2>
<p>Carregar no botão vermelho <b>▶ Disparar</b> (ou <b>F5</b>). O texto aparece no
iMac e no monitor do estúdio e começa a andar depois de 3 segundos.</p>

<h2>Teclas com o texto no ar</h2>
<table border="1" cellspacing="0" cellpadding="7" width="100%">
<tr><td width="30%"><b>Barra de espaço</b></td><td>Parar e continuar</td></tr>
<tr><td><b>↑</b></td><td>Mais depressa</td></tr>
<tr><td><b>↓</b></td><td>Mais devagar. Continuando a carregar, o texto pára
    e depois <b>anda para trás</b></td></tr>
<tr><td><b>+</b> &nbsp; <b>−</b></td><td>Letra maior ou menor</td></tr>
<tr><td><b>←</b> &nbsp; <b>→</b></td><td>Margens</td></tr>
<tr><td><b>Page Up</b> &nbsp; <b>Page Down</b></td><td>Saltar para trás ou para a frente</td></tr>
<tr><td><b>Home</b></td><td>Voltar ao princípio</td></tr>
<tr><td><b>H</b></td><td>Mostrar a lista de teclas</td></tr>
<tr><td><b>Esc</b></td><td><b>Sair</b> e voltar ao guião</td></tr>
</table>

<h2>Dicas</h2>
<ul>
<li>Para retomar a meio, clicar na frase no guião, marcar
    <b>Começar onde está o cursor</b> e disparar.</li>
<li>Os blocos já lidos podem apagar-se no guião como em qualquer editor.
    <b>Anular</b> traz o texto de volta.</li>
</ul>

<hr>
<p align="center"><img src="logo.png"></p>
<p align="center" style="color:#a0a4ab; font-size:13px;">Desenvolvido pela ESECTV<br>
PontoESEC %VERSAO% · 2027</p>
"""


def mostrar_ajuda(pai):
    janela = QDialog(pai)
    janela.setWindowTitle("Ajuda")
    janela.resize(760, 720)
    texto = QTextBrowser()
    texto.setSearchPaths([str(Path(__file__).parent)])
    texto.setHtml(MANUAL.replace("%VERSAO%", VERSAO))
    texto.setStyleSheet("font-size:17px; background:#181818; color:#f0f0f0;")
    botoes = QDialogButtonBox()
    botoes.addButton("Fechar", QDialogButtonBox.ButtonRole.RejectRole)
    botoes.rejected.connect(janela.reject)
    coluna = QVBoxLayout(janela)
    coluna.addWidget(texto)
    coluna.addWidget(botoes)
    janela.exec()
