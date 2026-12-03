from pathlib import Path

import pytest

from ham_query_tui.codes import ALL_CLASS_CODES
from ham_query_tui.config import DEFAULT_SQLITE_PATH, USER_CONFIG, ConfigError, build_config


def test_defaults_point_at_the_mac_app_database():
    config = build_config([], discover=False)
    assert config.engine == "sqlite"
    assert config.sqlite_path == DEFAULT_SQLITE_PATH
    assert config.sqlite_path == Path.home() / "Library/Application Support/Ham Radio Query/licenses.sqlite"
    assert config.title_case is True
    assert config.statuses == frozenset({"A"})
    assert config.classes == ALL_CLASS_CODES
    assert config.license_site == "fcc"
    assert config.mysql.port == 3306
    assert config.postgres.port == 5432


def test_sqlite_rejects_server_switches():
    with pytest.raises(ConfigError, match="MySQL and PostgreSQL"):
        build_config(["--host", "localhost"], discover=False)


def test_cli_overrides_mysql_without_changing_postgres():
    config = build_config(
        ["--engine", "mysql", "--host", "10.0.0.5", "--port", "3307", "--no-title-case", "--status", "A,E"],
        discover=False,
    )
    assert config.engine == "mysql"
    assert config.mysql.host == "10.0.0.5"
    assert config.mysql.port == 3307
    assert config.postgres.host == "127.0.0.1"
    assert config.title_case is False
    assert config.statuses == frozenset({"A", "E"})


def test_any_clears_a_filter_and_all_selects_every_code():
    config = build_config(["--class", "any", "--status", "all"], discover=False)
    assert config.classes == frozenset()
    assert config.statuses == frozenset({"A", "C", "E", "L", "P", "T", "X"})


def test_config_file_and_cli_override(tmp_path: Path):
    path = tmp_path / "ham.toml"
    path.write_text(
        """
engine = "postgres"
license_site = "qrz"
title_case = false
statuses = []
classes = ["E"]
sqlite_path = "licenses.sqlite"

[postgres]
host = "db.local"
port = 5433
database = "licenses"
username = "reader"
password = "secret"

[mysql]
host = "mysql.local"
""",
        encoding="utf-8",
    )
    config = build_config(["--config", str(path), "--license-site", "fcc", "--class", "any"])
    assert config.engine == "postgres"
    assert config.license_site == "fcc"
    assert config.title_case is False
    assert config.statuses == frozenset()
    assert config.classes == frozenset()
    assert config.postgres.host == "db.local"
    assert config.postgres.port == 5433
    assert config.postgres.password == "secret"
    assert config.mysql.host == "mysql.local"
    assert config.sqlite_path == tmp_path / "licenses.sqlite"
    assert "password='***'" in repr(config.postgres)


def test_unknown_setting_is_rejected(tmp_path: Path):
    path = tmp_path / "ham.toml"
    path.write_text('theme = "dark"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="theme"):
        build_config(["--config", str(path)])


def test_missing_config_file_is_rejected(tmp_path: Path):
    with pytest.raises(ConfigError, match="not found"):
        build_config(["--config", str(tmp_path / "missing.toml")])


def test_user_config_constant_is_under_the_home_config_directory():
    assert USER_CONFIG == Path.home() / ".config" / "ham_query_tui" / "config.toml"
