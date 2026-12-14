#!/usr/bin/env bash
set -euo pipefail
CLUSTER_NAME="${CLUSTER_NAME:-keda-local}"
IMAGE="${IMAGE:-keda-inference-app:latest}"
docker build -t "$IMAGE" .
kind load docker-image "$IMAGE" --name "$CLUSTER_NAME"
kubectl apply -f k8s/common/redis.yaml
kubectl rollout status deployment/redis --timeout=180s
kubectl apply -f k8s/common/gateway.yaml
kubectl apply -f k8s/local/worker.yaml
kubectl apply -f k8s/common/scaledobject.yaml
echo "Local CPU profile deployed."
kubectl get pods
kubectl get scaledobjects
