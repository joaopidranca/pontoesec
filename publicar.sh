#!/bin/bash
# Publica a versão indicada em ajuda.py: commit, etiqueta e release com o zip.
set -e
cd "$(dirname "$0")"
NOTAS="${1:?Uso: bash publicar.sh \"o que mudou\"}"
VERSAO="$(sed -n 's/^VERSAO = "\([^"]*\)".*/\1/p' ajuda.py)"
if git rev-parse -q --verify "refs/tags/$VERSAO" >/dev/null; then
    echo "A $VERSAO já foi publicada. Sobe o número em ajuda.py."; exit 1
fi
PASTA="$(mktemp -d)"
mkdir "$PASTA/PontoESEC" "$PASTA/PontoESEC/guioes"
cp -p *.py *.sh *.svg logo.png *.desktop "$PASTA/PontoESEC/"
rm "$PASTA/PontoESEC/publicar.sh"
(cd "$PASTA" && zip -r -q "PontoESEC-$VERSAO.zip" PontoESEC)
git add -A
git diff --cached --quiet || git commit -q -m "$VERSAO: $NOTAS"
git tag "$VERSAO"
git push -q origin HEAD "$VERSAO"
gh release create "$VERSAO" "$PASTA/PontoESEC-$VERSAO.zip" --title "PontoESEC $VERSAO" --notes "$NOTAS"
