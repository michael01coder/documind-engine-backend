from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db
from app.main import app


@pytest.fixture
def db_session():
    return MagicMock()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def project_record(**overrides):
    values = {
        "id": uuid4(),
        "name": "Documind",
        "description": "Code documentation engine",
        "primary_language": "Python",
        "created_at": datetime.now(UTC),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_create_project(client, db_session):
    def persist_defaults(obj):
        obj.id = uuid4()

    def refresh_defaults(obj):
        obj.created_at = datetime.now(UTC)

    db_session.add.side_effect = persist_defaults
    db_session.refresh.side_effect = refresh_defaults
    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Documind",
            "description": "Engine",
            "primary_language": "Python",
        },
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Documind"
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


def test_list_projects(client, db_session):
    db_session.query.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
        project_record()
    ]
    response = client.get("/api/v1/projects")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_project_not_found(client, db_session):
    db_session.query.return_value.filter.return_value.first.return_value = None
    response = client.get(f"/api/v1/projects/{uuid4()}")
    assert response.status_code == 404


def test_update_project(client, db_session):
    project = project_record()
    db_session.query.return_value.filter.return_value.first.return_value = project
    response = client.patch(
        f"/api/v1/projects/{project.id}", json={"description": "Updated"}
    )
    assert response.status_code == 200
    assert response.json()["description"] == "Updated"
    db_session.commit.assert_called_once()


def test_delete_project(client, db_session):
    project = project_record()
    db_session.query.return_value.filter.return_value.first.return_value = project
    response = client.delete(f"/api/v1/projects/{project.id}")
    assert response.status_code == 204
    db_session.delete.assert_called_once_with(project)
    db_session.commit.assert_called_once()
