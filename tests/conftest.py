import pytest
import app.gateway as gateway
from fastapi.testclient import TestClient


class FakeRedis:
    def __init__(self):
        self.hashes = {}
        self.queue = []

    async def ping(self):
        return True

    async def hset(self, key, mapping):
        self.hashes.setdefault(key, {}).update(mapping)

    async def expire(self, key, ttl):
        return True

    async def rpush(self, key, value):
        self.queue.append((key, value))

    async def hgetall(self, key):
        return self.hashes.get(key, {})

    async def aclose(self):
        pass


@pytest.fixture
def client(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(gateway, "redis_client", fake)
    return TestClient(gateway.app), fake
