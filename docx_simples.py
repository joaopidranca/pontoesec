"""Leitura de .docx sem bibliotecas externas: parágrafos com negrito, itálico e sublinhado."""
import zipfile
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _ligado(rpr, nome):
    el = None if rpr is None else rpr.find(W + nome)
    return el is not None and el.get(W + "val") not in ("0", "false", "none", "off")


def ler_docx(caminho):
    """Devolve uma lista de parágrafos; cada um é uma lista de (texto, formato)."""
    with zipfile.ZipFile(caminho) as z:
        raiz = ElementTree.fromstring(z.read("word/document.xml"))
    paragrafos = []
    for p in raiz.iter(W + "p"):
        trocos = []
        for r in p.iter(W + "r"):
            rpr = r.find(W + "rPr")
            formato = {k: True for k in ("b", "i", "u") if _ligado(rpr, k)}
            texto = ""
            for el in r:
                if el.tag == W + "t":
                    texto += el.text or ""
                elif el.tag == W + "tab":
                    texto += "\t"
                elif el.tag in (W + "br", W + "cr"):
                    texto += "\u2028"
            if texto:
                trocos.append((texto, formato))
        paragrafos.append(trocos)
    return paragrafos
