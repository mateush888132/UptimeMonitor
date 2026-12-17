import pytest

import database


@pytest.fixture
def temp_db(tmp_path):
    db_file = str(tmp_path / "test_uptime.db")
    database.init_db(db_file)
    return db_file