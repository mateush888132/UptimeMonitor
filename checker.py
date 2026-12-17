import time
import requests

import database

DEFAULT_TIMEOUT = 15
SLOW_THRESHOLD_MS = 3000
RETRY_DELAY_SECONDS = 2
FAILURES_BEFORE_ALERT = 2
FAILURE_STATUSES = ("down", "client_error")


def _single_attempt(url, timeout=DEFAULT_TIMEOUT, slow_threshold_ms=SLOW_THRESHOLD_MS):
    start = time.monotonic()
    try:
        response = requests.get(url, timeout=timeout)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        code = response.status_code

        if 200 <= code < 400:
            if elapsed_ms > slow_threshold_ms:
                return {
                    "status": "slow",
                    "http_code": code,
                    "response_time_ms": elapsed_ms,
                    "reason": f"Resposta lenta ({elapsed_ms}ms)",
                }
            return {
                "status": "up",
                "http_code": code,
                "response_time_ms": elapsed_ms,
                "reason": f"OK ({code})",
            }

        if 400 <= code < 500:
            return {
                "status": "client_error",
                "http_code": code,
                "response_time_ms": elapsed_ms,
                "reason": f"Erro do cliente ({code})",
            }

        return {
            "status": "down",
            "http_code": code,
            "response_time_ms": elapsed_ms,
            "reason": f"Erro do servidor ({code})",
        }
    except requests.exceptions.Timeout:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            "status": "down",
            "http_code": None,
            "response_time_ms": elapsed_ms,
            "reason": "Timeout",
        }
    except requests.exceptions.RequestException:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            "status": "down",
            "http_code": None,
            "response_time_ms": elapsed_ms,
            "reason": "Erro de conexão",
        }


def check_url(
    url,
    timeout=DEFAULT_TIMEOUT,
    slow_threshold_ms=SLOW_THRESHOLD_MS,
    retry_delay=RETRY_DELAY_SECONDS,
):
    first = _single_attempt(url, timeout=timeout, slow_threshold_ms=slow_threshold_ms)
    if first["status"] != "down":
        return first

    if retry_delay > 0:
        time.sleep(retry_delay)

    second = _single_attempt(url, timeout=timeout, slow_threshold_ms=slow_threshold_ms)
    if second["status"] == "up":
        return {
            **second,
            "status": "slow",
            "reason": f"Recuperado na 2ª tentativa ({second['response_time_ms']}ms)",
        }
    if second["status"] == "down":
        return {
            **second,
            "reason": f"{second['reason']} confirmado",
        }
    return second


def evaluate_alert(last_alerted_status, consecutive_failures, new_status):
    if new_status in FAILURE_STATUSES:
        failures = consecutive_failures + 1
        if failures >= FAILURES_BEFORE_ALERT and last_alerted_status != "down":
            return "down", "down", failures
        return None, last_alerted_status, failures

    failures = 0
    if last_alerted_status == "down":
        return "recovered", "up", failures
    return None, last_alerted_status, failures


def run_check_for_monitor(
    monitor,
    db_path=database.DEFAULT_DB_PATH,
    timeout=DEFAULT_TIMEOUT,
    slow_threshold_ms=SLOW_THRESHOLD_MS,
    retry_delay=RETRY_DELAY_SECONDS,
):
    result = check_url(
        monitor["url"],
        timeout=timeout,
        slow_threshold_ms=slow_threshold_ms,
        retry_delay=retry_delay,
    )
    database.save_check(
        monitor_id=monitor["id"],
        status=result["status"],
        http_code=result["http_code"],
        response_time_ms=result["response_time_ms"],
        reason=result["reason"],
        db_path=db_path,
    )

    alert_type, new_last_alerted, new_failures = evaluate_alert(
        monitor["last_alerted_status"],
        monitor["consecutive_failures"],
        result["status"],
    )
    database.update_monitor_state(
        monitor_id=monitor["id"],
        current_status=result["status"],
        last_alerted_status=new_last_alerted,
        consecutive_failures=new_failures,
        db_path=db_path,
    )

    if alert_type == "down":
        database.save_alert(
            monitor["id"],
            "down",
            f"{monitor['name']} caiu: {result['reason']}",
            db_path=db_path,
        )
    elif alert_type == "recovered":
        database.save_alert(
            monitor["id"],
            "recovered",
            f"{monitor['name']} voltou ao ar: {result['reason']}",
            db_path=db_path,
        )

    return result