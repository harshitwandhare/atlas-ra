"""API gateway: REST endpoints against a FakeProvider-wired app."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

from fastapi.testclient import TestClient

from atlas.memory.semantic import Doc

SKILL = "---\nname: demo\nversion: 1.0.0\ntriggers: demo\n---\nDemo body."


def wait_for_state(client: TestClient, task_id: str, state: str, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        task = client.get(f"/tasks/{task_id}").json()
        if task.get("state") == state:
            return task
        time.sleep(0.02)
    raise AssertionError(f"task {task_id} never reached {state}: {task}")


def test_submit_goal_and_lifecycle(make_app):
    api_main, fake = make_app()
    with TestClient(api_main.app) as client:
        resp = client.post("/goals", json={"goal": "Install StreamDiffusion"})
        assert resp.status_code == 200
        task_id = resp.json()["task_id"]

        task = wait_for_state(client, task_id, "done")
        assert task["team"] == "systems"
        assert "Smoke test passed" in task["result"]

        listing = client.get("/tasks").json()
        assert any(t["id"] == task_id for t in listing)


def test_list_tasks_filtered_by_state(make_app):
    api_main, fake = make_app()
    with TestClient(api_main.app) as client:
        task_id = client.post("/goals", json={"goal": "Install StreamDiffusion"}).json()["task_id"]
        wait_for_state(client, task_id, "done")

        done = client.get("/tasks?state=done").json()
        assert any(t["id"] == task_id for t in done)

        pending = client.get("/tasks?state=pending").json()
        assert not any(t["id"] == task_id for t in pending)


def test_list_tasks_invalid_state(make_app):
    api_main, _ = make_app()
    with TestClient(api_main.app) as client:
        resp = client.get("/tasks?state=bogus")
        assert resp.status_code == 400
        assert resp.json() == {"detail": "invalid state: bogus"}


def test_get_unknown_task(make_app):
    api_main, _ = make_app()
    with TestClient(api_main.app) as client:
        resp = client.get("/tasks/doesnotexist")
        assert resp.status_code == 404
        assert resp.json() == {"detail": "unknown task: doesnotexist"}


def test_skills_endpoint_lists_seeded_skill(make_app):
    api_main, _ = make_app(skill_files={"demo.md": SKILL})
    with TestClient(api_main.app) as client:
        skills = client.get("/skills").json()
        assert [s["name"] for s in skills] == ["demo"]
        assert skills[0]["triggers"] == ["demo"]


def test_approvals_roundtrip(make_app):
    api_main, _ = make_app()
    request_id = asyncio.run(api_main.approvals.request("delete_path", {"path": "C:/tmp/x"}))
    with TestClient(api_main.app) as client:
        pending = client.get("/approvals").json()
        assert pending[0]["id"] == request_id
        assert pending[0]["state"] == "pending"

        resolved = client.post(f"/approvals/{request_id}", json={"approved": True}).json()
        assert resolved["state"] == "approved"

        assert client.get("/approvals").json()[0]["state"] == "approved"

        second = client.post(f"/approvals/{request_id}", json={"approved": False})
        assert second.status_code == 409
        assert client.get("/approvals").json()[0]["state"] == "approved"


def test_decide_unknown_approval(make_app):
    api_main, _ = make_app()
    with TestClient(api_main.app) as client:
        resp = client.post("/approvals/doesnotexist", json={"approved": True})
        assert resp.status_code == 404
        assert resp.json() == {"detail": "unknown approval: doesnotexist"}


def test_ingest_endpoint_text_file(make_app, tmp_path):
    api_main, _ = make_app()
    source = tmp_path / "notes.txt"
    source.write_text("Wan 2.2 fits in 10GB with the 5B model.", encoding="utf-8")

    with TestClient(api_main.app) as client:
        result = client.post("/ingest", json={"source": str(source)}).json()
        assert result["chars"] > 0 and "id" in result

    # The store lands in the configured directory, not the working directory.
    assert (tmp_path / "semantic" / "docs.jsonl").exists()
    assert not (Path.cwd() / ".atlas_semantic").exists()


def test_ingest_runs_off_the_event_loop(make_app, monkeypatch):
    api_main, _ = make_app()
    on_loop = []

    def fake_ingest(source, store):
        try:
            asyncio.get_running_loop()
            on_loop.append(True)
        except RuntimeError:
            on_loop.append(False)
        return Doc(id="abc", text="hello", source=source)

    monkeypatch.setattr("atlas.ingest.ingest", fake_ingest)
    with TestClient(api_main.app) as client:
        result = client.post("/ingest", json={"source": "notes.txt"}).json()

    assert result["chars"] == 5
    assert on_loop == [False]


def test_ingest_missing_file_is_404(make_app, tmp_path):
    api_main, _ = make_app()
    with TestClient(api_main.app) as client:
        resp = client.post("/ingest", json={"source": str(tmp_path / "gone.txt")})

    assert resp.status_code == 404


def test_websocket_receives_task_events(make_app):
    api_main, _ = make_app()
    with TestClient(api_main.app) as client:
        with client.websocket_connect("/ws") as ws:
            task_id = client.post("/goals", json={"goal": "stream me"}).json()["task_id"]
            wait_for_state(client, task_id, "done")

            seen_states = []
            for _ in range(20):
                event = ws.receive_json()
                if event.get("type") == "task_state":
                    seen_states.append(event["payload"]["state"])
                if "done" in seen_states:
                    break
            assert "done" in seen_states
