import database


def test_calculate_uptime_without_checks(temp_db):
    monitor_id = database.add_monitor("Vazio", "https://exemplo.com", db_path=temp_db)
    assert database.calculate_uptime(monitor_id, db_path=temp_db) is None


def test_calculate_uptime_counts_up_and_slow_as_online(temp_db):
    monitor_id = database.add_monitor("API", "https://api.exemplo.com", db_path=temp_db)

    database.save_check(monitor_id, "up", 200, 120, "OK (200)", db_path=temp_db)
    database.save_check(monitor_id, "slow", 200, 4200, "Resposta lenta", db_path=temp_db)
    database.save_check(monitor_id, "down", 500, 300, "Erro do servidor", db_path=temp_db)
    database.save_check(monitor_id, "client_error", 404, 150, "Erro do cliente", db_path=temp_db)

    assert database.calculate_uptime(monitor_id, db_path=temp_db) == 50.0


def test_calculate_uptime_all_online(temp_db):
    monitor_id = database.add_monitor("Site", "https://site.exemplo.com", db_path=temp_db)

    database.save_check(monitor_id, "up", 200, 100, "OK (200)", db_path=temp_db)
    database.save_check(monitor_id, "slow", 200, 3500, "Resposta lenta", db_path=temp_db)

    assert database.calculate_uptime(monitor_id, db_path=temp_db) == 100.0