#!/usr/bin/env bash
set -euo pipefail
COUNT="${1:-10}"
URL="${URL:-http://127.0.0.1:8000}"
for i in $(seq 1 "$COUNT"); do
  curl -fsS "$URL/jobs" -H 'Content-Type: application/json' \
    -d "{\"payload\":{\"prompt\":\"Explain Kubernetes autoscaling. Request ${i}.\"}}"
  echo
done
