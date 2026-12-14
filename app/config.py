import os

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
QUEUE_NAME = os.getenv("QUEUE_NAME", "inference:requests")
JOB_KEY_PREFIX = os.getenv("JOB_KEY_PREFIX", "inference:job:")
JOB_TTL_SECONDS = int(os.getenv("JOB_TTL_SECONDS", "86400"))
WORKER_MODE = os.getenv("WORKER_MODE", "mock").lower()
VLLM_URL = os.getenv("VLLM_URL", "http://127.0.0.1:8000/v1/chat/completions")
VLLM_MODEL = os.getenv("VLLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "EMPTY")
VLLM_TIMEOUT_SECONDS = float(os.getenv("VLLM_TIMEOUT_SECONDS", "180"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "256"))
