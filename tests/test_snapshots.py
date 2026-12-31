from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db
from app.main import app
from app.services import snapshot_service


@pytest.fixture
def client():
    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def snapshot_record(**overrides):
    values = {
        "id": uuid4(),
        "project_id": uuid4(),
        "version_number": 1,
        "status": "PENDING",
        "file_count": 0,
        "symbol_count": 0,
        "error_message": None,
        "created_at": datetime.now(UTC),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_create_snapshot(client, monkeypatch):
    snapshot = snapshot_record()
    monkeypatch.setattr(
        snapshot_service, "create_snapshot", lambda db, project_id: snapshot
    )

    response = client.post(f"/api/v1/projects/{snapshot.project_id}/snapshots")

    assert response.status_code == 201
    assert response.json()["version_number"] == 1
    assert response.json()["status"] == "PENDING"


def test_create_snapshot_for_missing_project(client, monkeypatch):
    monkeypatch.setattr(
        snapshot_service, "create_snapshot", lambda db, project_id: None
    )

    response = client.post(f"/api/v1/projects/{uuid4()}/snapshots")

    assert response.status_code == 404


def test_list_snapshots(client, monkeypatch):
    project_id = uuid4()
    monkeypatch.setattr(
        snapshot_service,
        "list_snapshots",
        lambda db, requested_project_id, skip, limit: [
            snapshot_record(project_id=requested_project_id)
        ],
    )

    response = client.get(f"/api/v1/projects/{project_id}/snapshots")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_snapshot_not_found(client, monkeypatch):
    monkeypatch.setattr(snapshot_service, "get_snapshot", lambda db, snapshot_id: None)

    response = client.get(f"/api/v1/snapshots/{uuid4()}")

    assert response.status_code == 404


def test_update_snapshot(client, monkeypatch):
    snapshot = snapshot_record()
    monkeypatch.setattr(
        snapshot_service, "get_snapshot", lambda db, snapshot_id: snapshot
    )

    def update(db, record, data):
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(record, key, value)
        return record

    monkeypatch.setattr(snapshot_service, "update_snapshot", update)
    response = client.patch(
        f"/api/v1/snapshots/{snapshot.id}",
        json={"status": "COMPLETED", "file_count": 12, "symbol_count": 30},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "COMPLETED"
    assert response.json()["file_count"] == 12


def test_delete_snapshot(client, monkeypatch):
    snapshot = snapshot_record()
    monkeypatch.setattr(
        snapshot_service, "get_snapshot", lambda db, snapshot_id: snapshot
    )
    deleted = []
    monkeypatch.setattr(
        snapshot_service,
        "delete_snapshot",
        lambda db, record: deleted.append(record.id),
    )

    response = client.delete(f"/api/v1/snapshots/{snapshot.id}")

    assert response.status_code == 204
    assert deleted == [snapshot.id]
