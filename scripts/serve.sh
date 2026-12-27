#!/usr/bin/env bash
# Local VisionPsy2-850M via llama-server. Small ctx + 2 threads: runs on a
# modest CPU laptop, no GPU, no cloud, no API key.
set -euo pipefail
cd "$(dirname "$0")/.."
SERVER=bin/llama-server
[ -x "$SERVER" ] || SERVER=llama.cpp/build_cpu/bin/llama-server
export LD_LIBRARY_PATH="$PWD/bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$SERVER" \
  -m models/VisionPsy2-850M-q4_k_m-imat.gguf \
  --mmproj models/mmproj-VisionPsy2-850M-q8.gguf \
  --alias VisionPsy2-850M \
  -c 8192 -ngl 0 -t 2 \
  --image-min-tokens 64 --image-max-tokens 4096 \
  --jinja --chat-template-kwargs '{"enable_thinking":false}' \
  --host 127.0.0.1 --port 8080
