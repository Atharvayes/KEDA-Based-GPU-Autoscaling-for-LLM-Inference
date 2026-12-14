#!/usr/bin/env bash
set -euo pipefail
kubectl delete -f k8s/common/scaledobject.yaml --ignore-not-found
kubectl delete -f k8s/local/worker.yaml --ignore-not-found
kubectl delete -f k8s/gpu/worker-vllm-gpu.yaml --ignore-not-found
kubectl delete -f k8s/common/gateway.yaml --ignore-not-found
kubectl delete -f k8s/common/redis.yaml --ignore-not-found
if command -v kind >/dev/null 2>&1 && kind get clusters | grep -qx "${CLUSTER_NAME:-keda-local}"; then
  kind delete cluster --name "${CLUSTER_NAME:-keda-local}"
fi
