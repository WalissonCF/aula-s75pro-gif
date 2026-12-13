#!/bin/zsh
# Instala o que o projeto precisa no macOS (rode uma vez).
# Installs everything this project needs on macOS (run once).
set -e
cd "$(dirname "$0")"

if [[ "$(uname)" != "Darwin" ]]; then
  echo "Este projeto é só para macOS. / This project is macOS-only."; exit 1
fi

if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [[ -x $b ]] && eval "$($b shellenv)" && break
  done
fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew não encontrado. Instale em https://brew.sh e rode este script de novo."
  echo "Homebrew not found. Install it from https://brew.sh and run this script again."
  exit 1
fi

echo "==> brew install hidapi ffmpeg"
brew list hidapi >/dev/null 2>&1 || brew install hidapi
brew list ffmpeg >/dev/null 2>&1 || brew install ffmpeg

echo "==> Python venv + Pillow"
python3 -m venv .venv
./.venv/bin/pip install -q --upgrade pip
./.venv/bin/pip install -q -r requirements.txt

chmod +x "Enviar GIF para o S75 Pro.command" enviar_gif.py
echo
echo "Pronto! Ligue o teclado no cabo USB-C e dê dois cliques em 'Enviar GIF para o S75 Pro.command'."
echo "Done! Plug the keyboard in with a USB-C cable and double-click 'Enviar GIF para o S75 Pro.command'."
