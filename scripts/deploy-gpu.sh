#!/usr/bin/env bash
set -euo pipefail
echo "This applies GPU resources to the CURRENT kubectl context."
echo "Confirm this is your Linux NVIDIA GPU cluster."
read -r -p "Type APPLY-GPU to continue: " confirm
[[ "$confirm" == "APPLY-GPU" ]] || { echo "Aborted."; exit 1; }
kubectl apply -f k8s/common/redis.yaml
kubectl rollout status deployment/redis --timeout=180s
kubectl apply -f k8s/common/gateway.yaml
kubectl apply -f k8s/common/scaledobject.yaml
kubectl apply -f k8s/gpu/worker-vllm-gpu.yaml
kubectl get pods -o wide
