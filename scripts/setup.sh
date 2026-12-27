#!/usr/bin/env bash
# ShareSafe Psy setup — $0, everything local. CPU build of llama.cpp (pinned
# tag b11938, the tag QVAC's own VisionPsy2 scripts test with) + GGUF weights.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p models
[ -f models/VisionPsy2-850M-q4_k_m-imat.gguf ] || curl -L --fail -o models/VisionPsy2-850M-q4_k_m-imat.gguf \
  https://huggingface.co/qvac/VisionPsy2-850M-GGUF/resolve/main/VisionPsy2-850M-q4_k_m-imat.gguf
[ -f models/mmproj-VisionPsy2-850M-q8.gguf ] || curl -L --fail -o models/mmproj-VisionPsy2-850M-q8.gguf \
  https://huggingface.co/qvac/VisionPsy2-850M-GGUF/resolve/main/mmproj-VisionPsy2-850M-q8.gguf
# Linux x86_64: official prebuilt of the pinned tag (22 MB). Other platforms:
# build from source with the cmake commands in README / QVAC's scripts.
if [ ! -x bin/llama-server ]; then
  mkdir -p bin
  curl -L --fail -o /tmp/llama-b11938.tar.gz \
    https://github.com/ggml-org/llama.cpp/releases/download/b11938/llama-b11938-bin-ubuntu-x64.tar.gz
  tar -xzf /tmp/llama-b11938.tar.gz -C bin --strip-components=1 --no-same-owner
fi
echo "Setup done. Next: ./scripts/serve.sh  (terminal 1)  and  .venv/bin/python -m sharesafe.app  (terminal 2)"
