#!/usr/bin/env bash
# Download PaddleOCR-VL-1.6 (1.8 GB) into ./models/PaddleOCR-VL-1.6
set -euo pipefail

DEST="${1:-./models/PaddleOCR-VL-1.6}"
mkdir -p "$(dirname "$DEST")"

if [ -f "$DEST/model.safetensors" ]; then
  SIZE="$(wc -c < "$DEST/model.safetensors" 2>/dev/null || echo 0)"
  if [ "${SIZE:-0}" -gt 1000000000 ]; then
    echo "Model already present: $DEST"
    exit 0
  fi
fi

export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"

if command -v hf >/dev/null 2>&1; then
  hf download PaddlePaddle/PaddleOCR-VL-1.6 --local-dir "$DEST"
elif command -v huggingface-cli >/dev/null 2>&1; then
  huggingface-cli download PaddlePaddle/PaddleOCR-VL-1.6 --local-dir "$DEST"
elif command -v modelscope >/dev/null 2>&1; then
  modelscope download --model PaddlePaddle/PaddleOCR-VL-1.6 --local_dir "$DEST"
else
  echo "No downloader found. Install one of:" >&2
  echo "  pip install -U huggingface_hub      # then rerun" >&2
  echo "  pip install -U modelscope           # then rerun" >&2
  exit 1
fi

echo "Done. Model at: $DEST"
