#!/usr/bin/env bash
# Instala y ejecuta Ollama dentro del proyecto (Linux x86-64), sin sudo.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
dir="$root/.ollama"
version="v0.40.26"
sha256="af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d"
model="${INVENTORY_MODEL:-qwen3.5:4b}"
export HOME="$dir/home" OLLAMA_MODELS="$dir/models"
# Sin funciones de nube: todo se ejecuta en este equipo.
export OLLAMA_HOST="127.0.0.1:11434" OLLAMA_NO_CLOUD=1

running() { [[ -f "$dir/pid" ]] && kill -0 "$(cat "$dir/pid")" 2>/dev/null; }

case "${1:-}" in
  install)
    if [[ ! -x "$dir/dist/bin/ollama" ]]; then
      mkdir -p "$dir/dist"
      curl -fL -o "$dir/ollama.tar.zst" \
        "https://github.com/ollama/ollama/releases/download/$version/ollama-linux-amd64.tar.zst"
      echo "$sha256  $dir/ollama.tar.zst" | sha256sum -c -
      tar --zstd -xf "$dir/ollama.tar.zst" -C "$dir/dist"
      rm "$dir/ollama.tar.zst"
    fi
    "$0" start
    "$dir/dist/bin/ollama" pull "$model"
    ;;
  start)
    running && { echo "Ollama ya está en ejecución."; exit 0; }
    mkdir -p "$HOME" "$OLLAMA_MODELS"
    nohup "$dir/dist/bin/ollama" serve > "$dir/server.log" 2>&1 &
    echo $! > "$dir/pid"
    for _ in {1..30}; do
      running || break
      curl -fs "http://$OLLAMA_HOST/api/version" >/dev/null && { echo "Ollama iniciado."; exit 0; }
      sleep 1
    done
    echo "Ollama no inició; revisa .ollama/server.log" >&2; exit 1
    ;;
  stop)
    running || { echo "Ollama no está en ejecución."; exit 0; }
    kill "$(cat "$dir/pid")"; rm "$dir/pid"; echo "Ollama detenido."
    ;;
  status) running && "$dir/dist/bin/ollama" ps || echo "Ollama no está en ejecución." ;;
  *) echo "Uso: $0 {install|start|stop|status}" >&2; exit 2 ;;
esac
