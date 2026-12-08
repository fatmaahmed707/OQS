"""Configuration is environment-driven: changing DB_HOST must not require code changes."""
import pytest

from app.config import build_database_url, load_config

BASE = {"DB_NAME": "quizdb", "DB_USER": "u", "DB_PASSWORD": "p@ss/w:rd", "DB_PORT": "5432", "SECRET_KEY": "s"}


@pytest.mark.parametrize("host", ["localhost", "quiz-db", "192.168.64.10"])
def test_db_host_comes_from_environment(host):
    url = build_database_url({**BASE, "DB_HOST": host})
    assert url.host == host and url.database == "quizdb" and url.drivername == "postgresql+psycopg2"


def test_password_with_special_characters_is_escaped():
    rendered = build_database_url({**BASE, "DB_HOST": "h"}).render_as_string(hide_password=False)
    assert "p%40ss%2Fw%3Ard" in rendered


def test_missing_variables_raise_clear_error():
    with pytest.raises(RuntimeError, match="DB_HOST"):
        build_database_url({"DB_NAME": "x", "DB_USER": "u", "DB_PASSWORD": "p"})


def test_secret_key_is_mandatory():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        load_config({**BASE, "DB_HOST": "h", "SECRET_KEY": ""})
