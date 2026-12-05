#!/usr/bin/env bash
# Warm up once, then measure N sequential requests against /v1/ocr.
# Usage: ./scripts/bench.sh page.png [runs] [url]
set -euo pipefail

IMAGE="${1:?usage: bench.sh page.png [runs] [url]}"
RUNS="${2:-3}"
URL="${3:-http://localhost:8011}"

echo "Warmup..."
curl -s -o /dev/null -X POST "$URL/v1/ocr" -F "file=@${IMAGE}"

echo "Runs (seconds per page):"
for i in $(seq 1 "$RUNS"); do
  curl -s -o /dev/null -w "%{time_total}\n" -X POST "$URL/v1/ocr" -F "file=@${IMAGE}"
done
