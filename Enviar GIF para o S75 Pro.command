#!/bin/zsh
# Duplo clique: escolhe um GIF, imagem ou vídeo e envia para a tela do AULA S75 Pro.
cd "$(dirname "$0")"
ARQ=$(osascript -e 'POSIX path of (choose file with prompt "Escolha o GIF, imagem ou vídeo para a tela do S75 Pro" of type {"public.image", "public.movie"})' 2>/dev/null)
if [ -z "$ARQ" ]; then echo "Nenhum arquivo escolhido."; exit 0; fi

EXTRA=()
case "${ARQ:l}" in
  *.mp4|*.mov|*.m4v|*.mkv|*.webm|*.avi|*.wmv|*.flv)
    INICIO=$(osascript -e 'text returned of (display dialog "De onde começar o trecho? (ex.: 1:23 ou 83)" default answer "0")' 2>/dev/null) || exit 0
    DURACAO=$(osascript -e 'text returned of (display dialog "Quantos segundos pegar? (4 segundos ≈ 2 min de envio)" default answer "4")' 2>/dev/null) || exit 0
    EXTRA=(--inicio "$INICIO" --duracao "${DURACAO//,/.}")
    ;;
esac

echo "Lembre: o teclado tem que estar no CABO USB-C."
echo
./.venv/bin/python enviar_gif.py "$ARQ" "${EXTRA[@]}"
echo
read -k1 "?Aperte qualquer tecla para fechar."
