# KEDA-Based GPU Autoscaler for LLM Inference

A reference project connecting FastAPI → Redis → KEDA → Kubernetes GPU inference workers → vLLM.

## Two deployment profiles

- **Local CPU demo (Mac-friendly):** Kind, Redis, FastAPI, KEDA and mock workers. Demonstrates queue-driven `0 → 3 → 0` pod scaling without an NVIDIA GPU.
- **GPU profile (Linux + NVIDIA):** KEDA scales worker pods. Each pod runs a vLLM server plus a Redis queue consumer and requests one NVIDIA GPU. A separate node autoscaler (AWS Karpenter, Cluster Autoscaler, or a managed node-pool autoscaler) provisions GPU nodes when pods cannot be scheduled.

**Important:** KEDA scales pods; it does not provision GPU nodes. The included Karpenter YAML files are AWS templates with placeholders, not universally deployable manifests. The GPU profile requires a configured Linux NVIDIA Kubernetes cluster.

## Architecture

```mermaid
flowchart TD
 C[Client] --> G[FastAPI Gateway]
 G -->|enqueue| R[(Redis list)]
 K[KEDA Redis scaler] -->|queue depth| R
 K -->|replica count| D[GPU worker Deployment]
 D --> V[vLLM server]
 D --> W[Redis queue consumer]
 W -->|consume| R
 W -->|inference request| V
 W --> H[(Redis job status hashes)]
 D -. pending GPU pod .-> N[Node autoscaler]
 N -. provisions GPU node .-> D
```

## Project structure

```text
KEDA-GPU-Autoscaler/
├── app/                         # Gateway, queue worker, config
├── k8s/
│   ├── common/                   # Redis, gateway, KEDA ScaledObject
│   ├── local/                    # CPU/mock worker
│   └── gpu/                      # vLLM + NVIDIA GPU worker and Karpenter templates
├── scripts/                      # Kind setup, deploy, load test, cleanup
├── tests/                         # Gateway tests
├── Dockerfile
├── .env.example
└── README.md
```

## Requirements

### Local Mac demo
Docker Desktop, `kind`, `kubectl`, `curl`; Python 3.11/3.12 for local tests.

### GPU deployment
Linux Kubernetes cluster, NVIDIA drivers/container toolkit, NVIDIA Device Plugin or GPU Operator, KEDA, a configured GPU node autoscaler, registry access, and enough GPU memory for the chosen model.

## Part A — Run the local CPU demo

```bash
chmod +x scripts/*.sh
./scripts/setup-kind.sh
./scripts/deploy-local.sh
```

In terminal 1:
```bash
kubectl port-forward service/inference-gateway 8000:8000
```

In terminal 2:
```bash
curl -s http://127.0.0.1:8000/jobs \
  -H 'Content-Type: application/json' \
  -d '{"payload":{"prompt":"Explain event-driven autoscaling."}}'
```

The response contains `job_id`. Poll it:
```bash
curl -s http://127.0.0.1:8000/jobs/<JOB_ID>
```

Send a burst and observe scaling:
```bash
./scripts/submit-burst.sh 10
./scripts/watch-scaling.sh
```

Useful diagnostics:
```bash
kubectl get pods -w
kubectl get deployment inference-worker
kubectl get scaledobject inference-worker-scaler
kubectl describe scaledobject inference-worker-scaler
kubectl get hpa
kubectl logs deployment/inference-gateway
kubectl logs deployment/inference-worker
```

Expected demonstration: queued jobs cause worker replicas to increase up to 3; after the queue drains and cooldown expires, the deployment can return to zero. Timing is asynchronous and depends on KEDA polling and Kubernetes scheduling.

## Part B — GPU + vLLM profile

**Do not apply this profile to your Mac Kind cluster.** It requires Linux nodes with NVIDIA GPUs.

1. Confirm GPU capacity and device plugin:
   ```bash
   kubectl get nodes
   kubectl describe nodes | grep -A5 -i "nvidia.com/gpu"
   kubectl get pods -A | grep -i nvidia
   kubectl get pods -n keda
   ```
2. Build and push the app image to a registry accessible by the cluster:
   ```bash
   docker build -t YOUR_REGISTRY/keda-inference-app:1.0.0 .
   docker push YOUR_REGISTRY/keda-inference-app:1.0.0
   ```
   Update the `image:` field in `k8s/common/gateway.yaml` and `k8s/gpu/worker-vllm-gpu.yaml`.
3. Apply shared services:
   ```bash
   kubectl apply -f k8s/common/redis.yaml
   kubectl rollout status deployment/redis --timeout=180s
   kubectl apply -f k8s/common/gateway.yaml
   kubectl apply -f k8s/common/scaledobject.yaml
   ```
4. Configure node autoscaling. For AWS Karpenter, customize `k8s/gpu/karpenter/` for your account, region, IAM role, subnet/security-group tags, instance types, and installed Karpenter API version. For other clouds, use the provider's GPU node-pool autoscaler. Do not apply AWS templates to another cloud.
5. Apply the GPU worker:
   ```bash
   kubectl apply -f k8s/gpu/worker-vllm-gpu.yaml
   kubectl get pods -w
   ```
6. Submit a prompt through the same `/jobs` API. Inspect:
   ```bash
   kubectl logs deployment/inference-worker -c queue-consumer
   kubectl logs deployment/inference-worker -c vllm
   kubectl describe pod <GPU_WORKER_POD>
   ```

The GPU worker pod contains a vLLM OpenAI-compatible server and a queue-consumer sidecar. The vLLM container requests `nvidia.com/gpu: 1`; the consumer waits for vLLM's health endpoint before taking a queued job. KEDA scales the pod; the node autoscaler provisions GPU nodes if the pod remains unschedulable.

## Cold-start handling

Implemented:
- Redis buffers requests while replicas are zero or starting.
- The GPU-profile consumer waits for the vLLM health endpoint before consuming work.

Documented optimization options (not implemented or benchmarked here):
- Pre-pull container images on GPU nodes.
- Cache model weights on persistent or node-local storage.
- Keep a warm GPU replica/node for latency-sensitive workloads.
- Predict demand with scheduled or predictive scaling.
- Measure node provisioning, image pull, model loading, queue wait and time-to-first-token separately.

Scale-to-zero reduces idle cost but increases cold-start latency. Warm capacity reduces latency but costs more.

## Configuration

`k8s/common/scaledobject.yaml`:
| Setting | Value |
|---|---:|
| ScaledObject | `inference-worker-scaler` |
| Redis list | `inference:requests` |
| Minimum replicas | 0 |
| Maximum replicas | 3 |
| Polling interval | 5 seconds |
| Cooldown | 30 seconds |
| Queue target | 1 item |

Only deploy one worker profile at a time; both profiles use Deployment name `inference-worker`.

## API

- `GET /health`
- `POST /jobs` with `{"payload":{"prompt":"..."}}`
- `GET /jobs/{job_id}`

## Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r app/requirements.txt
pytest -q
```

## Cleanup

```bash
./scripts/cleanup.sh
```

## Known limitations / production hardening

This is an interview/learning reference, not a turnkey production platform. Redis is unauthenticated in the demo. Redis `BLPOP` removes a job immediately; a worker crash after pop can lose it. For stronger delivery guarantees use Redis Streams with consumer groups or a durable queue. Add authentication, TLS, rate limits, queue bounds, retries, dead-letter handling, idempotency, graceful shutdown, metrics, tracing, alerts, secrets management, image scanning and load testing before production.
