import json
import uuid
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as redis
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.config import JOB_KEY_PREFIX, JOB_TTL_SECONDS, QUEUE_NAME, REDIS_URL

app = FastAPI(title="KEDA Inference Gateway", version="2.0.0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)


class JobRequest(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@app.get("/health")
async def health():
    try:
        await redis_client.ping()
        return {"status": "ok", "redis": "connected"}
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail="Redis unavailable") from exc


@app.post("/jobs", status_code=202)
async def submit_job(request: JobRequest):
    job_id = str(uuid.uuid4())
    created_at = utc_now()
    job = {"job_id": job_id, "payload": request.payload, "created_at": created_at}
    key = f"{JOB_KEY_PREFIX}{job_id}"
    try:
        await redis_client.hset(key, mapping={
            "status": "queued",
            "payload": json.dumps(request.payload),
            "created_at": created_at,
        })
        await redis_client.expire(key, JOB_TTL_SECONDS)
        await redis_client.rpush(QUEUE_NAME, json.dumps(job))
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail="Could not enqueue job") from exc
    return {"job_id": job_id, "status": "queued", "status_url": f"/jobs/{job_id}"}


@app.get("/jobs/{job_id}")
async def get_job(job_id: str):
    try:
        record = await redis_client.hgetall(f"{JOB_KEY_PREFIX}{job_id}")
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail="Redis unavailable") from exc
    if not record:
        raise HTTPException(status_code=404, detail="Job not found")
    result: dict[str, Any] = {
        "job_id": job_id,
        "status": record.get("status"),
        "created_at": record.get("created_at"),
    }
    for field in ("started_at", "completed_at", "error"):
        if record.get(field):
            result[field] = record[field]
    if record.get("result"):
        result["result"] = json.loads(record["result"])
    return result


@app.on_event("shutdown")
async def shutdown():
    await redis_client.aclose()
