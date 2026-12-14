import json


def test_health(client):
    test_client, _ = client
    response = test_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_submit_and_fetch_job(client):
    test_client, fake = client
    submitted = test_client.post("/jobs", json={"payload": {"prompt": "hello"}})
    assert submitted.status_code == 202
    job_id = submitted.json()["job_id"]
    assert len(fake.queue) == 1
    queue_name, raw_job = fake.queue[0]
    assert queue_name == "inference:requests"
    assert json.loads(raw_job)["job_id"] == job_id
    fetched = test_client.get(f"/jobs/{job_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "queued"


def test_missing_job_returns_404(client):
    test_client, _ = client
    response = test_client.get("/jobs/not-a-real-job")
    assert response.status_code == 404
