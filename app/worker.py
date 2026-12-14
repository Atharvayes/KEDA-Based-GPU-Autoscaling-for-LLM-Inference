import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import redis
import requests

from app.config import (
    JOB_KEY_PREFIX, JOB_TTL_SECONDS, MAX_TOKENS, QUEUE_NAME, REDIS_URL,
    VLLM_API_KEY, VLLM_MODEL, VLLM_TIMEOUT_SECONDS, VLLM_URL, WORKER_MODE,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
logger = logging.getLogger("inference-worker")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def wait_for_vllm() -> None:
    health_url = VLLM_URL.rsplit("/v1/", 1)[0] + "/health"
    while True:
        try:
            response = requests.get(health_url, timeout=3)
            if response.ok:
                logger.info("vLLM is healthy at %s", health_url)
                return
        except requests.RequestException:
            pass
        logger.info("Waiting for vLLM readiness at %s", health_url)
        time.sleep(3)


def process_payload(payload: dict[str, Any]) -> dict[str, Any]:
    prompt = str(payload.get("prompt") or payload.get("text") or "")
    if not prompt.strip():
        raise ValueError("payload must contain a non-empty 'prompt' or 'text' field")

    if WORKER_MODE == "mock":
        time.sleep(2)
        return {"mode": "mock", "message": "Mock job processed successfully",
                "input": payload, "processed_at": utc_now()}

    if WORKER_MODE != "vllm":
        raise ValueError(f"Unsupported WORKER_MODE: {WORKER_MODE}")

    response = requests.post(
        VLLM_URL,
        headers={"Authorization": f"Bearer {VLLM_API_KEY}"},
        json={
            "model": VLLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": MAX_TOKENS,
        },
        timeout=VLLM_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return {
        "mode": "vllm",
        "model": data.get("model", VLLM_MODEL),
        "answer": data["choices"][0]["message"]["content"],
        "usage": data.get("usage", {}),
        "processed_at": utc_now(),
    }


def run_worker() -> None:
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    if WORKER_MODE == "vllm":
        wait_for_vllm()
    logger.info("Worker started in %s mode; listening on %s", WORKER_MODE, QUEUE_NAME)

    while True:
        try:
            item = client.blpop(QUEUE_NAME, timeout=0)
            if item is None:
                continue
            _, raw_job = item
            job = json.loads(raw_job)
            job_id = job["job_id"]
            job_key = f"{JOB_KEY_PREFIX}{job_id}"
            client.hset(job_key, mapping={"status": "processing", "started_at": utc_now()})
            client.expire(job_key, JOB_TTL_SECONDS)
            try:
                result = process_payload(job.get("payload", {}))
                client.hset(job_key, mapping={
                    "status": "completed", "result": json.dumps(result),
                    "completed_at": utc_now(),
                })
                logger.info("Completed job %s", job_id)
            except Exception as exc:
                logger.exception("Job %s failed", job_id)
                client.hset(job_key, mapping={
                    "status": "failed", "error": str(exc), "completed_at": utc_now(),
                })
        except redis.RedisError:
            logger.exception("Redis operation failed; retrying in 2 seconds")
            time.sleep(2)
        except (ValueError, KeyError, TypeError):
            logger.exception("Invalid job message; discarding it")


if __name__ == "__main__":
    run_worker()
