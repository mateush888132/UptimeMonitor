from unittest.mock import Mock
import requests

import checker
import database


def _fake_response(status_code):
    response = Mock()
    response.status_code = status_code
    return response


def test_check_url_up_fast(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, timeout: _fake_response(200))

    result = checker.check_url("https://exemplo.com", slow_threshold_ms=3000, retry_delay=0)

    assert result["status"] == "up"
    assert result["http_code"] == 200
    assert result["reason"] == "OK (200)"


def test_check_url_slow(monkeypatch):
    ticks = iter([10.0, 14.5])
    monkeypatch.setattr(checker.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(requests, "get", lambda url, timeout: _fake_response(200))

    result = checker.check_url("https://exemplo.com", slow_threshold_ms=3000, retry_delay=0)

    assert result["status"] == "slow"
    assert result["http_code"] == 200
    assert result["response_time_ms"] == 4500


def test_check_url_client_error_does_not_retry(monkeypatch):
    calls = []

    def fake_get(url, timeout):
        calls.append(url)
        return _fake_response(404)

    monkeypatch.setattr(requests, "get", fake_get)

    result = checker.check_url("https://exemplo.com/nao-existe", retry_delay=0)

    assert result["status"] == "client_error"
    assert result["http_code"] == 404
    assert len(calls) == 1


def test_check_url_recovers_on_retry_as_slow(monkeypatch):
    responses = iter([
        requests.exceptions.Timeout(),
        _fake_response(200),
    ])

    def fake_get(url, timeout):
        item = next(responses)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(requests, "get", fake_get)

    result = checker.check_url("https://render-demo.onrender.com", retry_delay=0)

    assert result["status"] == "slow"
    assert result["http_code"] == 200
    assert "2ª tentativa" in result["reason"]


def test_check_url_500_confirmed(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, timeout: _fake_response(500))

    result = checker.check_url("https://exemplo.com", retry_delay=0)

    assert result["status"] == "down"
    assert result["http_code"] == 500
    assert "confirmado" in result["reason"]


def test_check_url_connection_error_confirmed(monkeypatch):
    def fake_get(url, timeout):
        raise requests.exceptions.ConnectionError()

    monkeypatch.setattr(requests, "get", fake_get)

    result = checker.check_url("https://offline.exemplo", retry_delay=0)

    assert result["status"] == "down"
    assert result["http_code"] is None
    assert "Erro de conexão confirmado" == result["reason"]


def test_evaluate_alert_requires_two_failures():
    alert, last, failures = checker.evaluate_alert(None, 0, "down")
    assert (alert, last, failures) == (None, None, 1)

    alert, last, failures = checker.evaluate_alert(last, failures, "down")
    assert (alert, last, failures) == ("down", "down", 2)

    alert, last, failures = checker.evaluate_alert(last, failures, "down")
    assert (alert, last, failures) == (None, "down", 3)


def test_evaluate_alert_recovery():
    alert, last, failures = checker.evaluate_alert("down", 2, "up")
    assert (alert, last, failures) == ("recovered", "up", 0)

    alert, last, failures = checker.evaluate_alert(last, failures, "up")
    assert (alert, last, failures) == (None, "up", 0)


def test_run_check_for_monitor_saves_alert_only_on_state_change(temp_db, monkeypatch):
    monitor_id = database.add_monitor("Demo Render", "https://exemplo.com", db_path=temp_db)
    monkeypatch.setattr(requests, "get", lambda url, timeout: _fake_response(500))

    checker.run_check_for_monitor(database.get_monitor(monitor_id, temp_db), db_path=temp_db, retry_delay=0)
    assert len(database.get_recent_alerts(db_path=temp_db)) == 0

    checker.run_check_for_monitor(database.get_monitor(monitor_id, temp_db), db_path=temp_db, retry_delay=0)
    alerts = database.get_recent_alerts(db_path=temp_db)
    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "down"

    checker.run_check_for_monitor(database.get_monitor(monitor_id, temp_db), db_path=temp_db, retry_delay=0)
    assert len(database.get_recent_alerts(db_path=temp_db)) == 1

    monkeypatch.setattr(requests, "get", lambda url, timeout: _fake_response(200))
    checker.run_check_for_monitor(database.get_monitor(monitor_id, temp_db), db_path=temp_db, retry_delay=0)
    alerts = database.get_recent_alerts(db_path=temp_db)
    assert len(alerts) == 2
    assert alerts[0]["alert_type"] == "recovered"