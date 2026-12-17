import pytest
from unittest.mock import Mock
import requests

from app import create_app
import database


@pytest.fixture
def client(temp_db):
    app = create_app(db_path=temp_db)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client, temp_db


def test_index_loads_empty(client):
    test_client, _ = client
    response = test_client.get("/")
    assert response.status_code == 200


def test_add_monitor_valid_and_invalid(client):
    test_client, db_path = client

    response = test_client.post(
        "/monitors",
        data={"name": "Demo Render", "url": "https://exemplo.com"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    monitors = database.list_monitors(db_path)
    assert len(monitors) == 1
    assert monitors[0]["name"] == "Demo Render"

    test_client.post("/monitors", data={"name": "Sem protocolo", "url": "exemplo.com"})
    assert len(database.list_monitors(db_path)) == 1


def test_detail_returns_404_for_missing_monitor(client):
    test_client, _ = client
    response = test_client.get("/monitors/999")
    assert response.status_code == 404


def test_check_one_saves_check(client, monkeypatch):
    test_client, db_path = client
    monitor_id = database.add_monitor("API", "https://api.exemplo.com", db_path=db_path)

    fake_response = Mock()
    fake_response.status_code = 200
    monkeypatch.setattr(requests, "get", lambda url, timeout: fake_response)

    response = test_client.post(f"/monitors/{monitor_id}/check", follow_redirects=False)
    assert response.status_code == 302

    checks = database.get_recent_checks(monitor_id, db_path=db_path)
    assert len(checks) == 1
    assert checks[0]["status"] == "up"

def test_delete_monitor(client):
    test_client, db_path = client
    monitor_id = database.add_monitor("Para apagar", "https://exemplo.com", db_path=db_path)

    response = test_client.post(f"/monitors/{monitor_id}/delete", follow_redirects=False)
    assert response.status_code == 302
    assert database.get_monitor(monitor_id, db_path=db_path) is None