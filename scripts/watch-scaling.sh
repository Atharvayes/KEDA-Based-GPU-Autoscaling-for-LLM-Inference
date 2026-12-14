#!/usr/bin/env bash
set -euo pipefail
watch -n 2 'kubectl get deployment inference-worker; echo; kubectl get pods -o wide; echo; kubectl get hpa'
