from pathlib import Path

import pytest

from ham_query_tui.config import build_config
from ham_query_tui.database import DatabaseError, LicenseDatabase
from ham_query_tui.query import LicenseQuery
from support import write_fixture


def _database(path: Path, **extra: str) -> LicenseDatabase:
    argv = ["--sqlite-path", str(path), *extra_args(extra)]
    return LicenseDatabase(build_config(argv, discover=False))


def extra_args(extra: dict[str, str]) -> list[str]:
    argv: list[str] = []
    for key, value in extra.items():
        argv.extend([key, value])
    return argv


def test_search_matches_the_whole_call_sign_and_title_cases_the_name(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    found = _database(path).search(LicenseQuery(call_sign="wd6bqx"))
    assert len(found) == 1
    record = found[0]
    assert record.call_sign == "WD6BQX"
    assert record.first_name == "Arthur"
    assert record.last_name == "Aronsen"
    assert record.street_address == "1501 Jordan Ln"
    assert record.city == "Emmett"
    assert record.operator_class_name == "General"
    assert record.license_status_name == "Active"
    assert record.frn == "0002436145"
    assert record.dmr_id == ""
    assert record.system_id == "1001"


def test_active_filter_skips_expired_licenses(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    database = _database(path)
    active = database.search(LicenseQuery(last_name="Aronsen", statuses=frozenset({"A"})))
    assert [record.call_sign for record in active] == ["WD6BQX"]
    both = database.search(LicenseQuery(last_name="Aronsen", statuses=frozenset({"A", "E"})))
    assert [record.call_sign for record in both] == ["WD6BQX", "N7ZZZ"]


def test_city_is_a_prefix_and_state_is_exact(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    database = _database(path)
    assert len(database.search(LicenseQuery(city="emm", state="id"))) == 2
    assert database.search(LicenseQuery(city="emmett", state="wa")) == []


def test_dmr_id_is_returned_for_the_matching_call_sign(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    found = _database(path).search(LicenseQuery(call_sign="KI7PSO"))
    assert len(found) == 1
    assert found[0].dmr_id == "3229049"
    assert found[0].operator_class_name == "Amateur Extra"


def test_missing_database_explains_that_it_has_not_been_created(tmp_path: Path):
    database = _database(tmp_path / "missing.sqlite")
    info = database.describe()
    assert info.missing
    with pytest.raises(DatabaseError, match="has not been created"):
        database.search(LicenseQuery(call_sign="W1AW"))


def test_mysql_without_an_import_table_is_ready_to_search():
    database = LicenseDatabase(build_config(["--engine", "mysql"], discover=False))

    def missing_table(settings, sql, parameters):
        del settings, sql, parameters
        raise DatabaseError("MySQL: (1146, \"Table 'fcc.app_info' doesn't exist\")")

    database._server_rows = missing_table  # type: ignore[method-assign]
    info = database.describe()
    assert info.missing is False
    assert info.imported_at is None
    assert "Enter a call sign" in info.idle_message()
    assert "1146" not in info.idle_message()


def test_mysql_connection_failure_is_still_reported():
    database = LicenseDatabase(build_config(["--engine", "mysql"], discover=False))

    def offline(settings, sql, parameters):
        del settings, sql, parameters
        raise DatabaseError("MySQL: (2003, \"Can't connect to MySQL server on '127.0.0.1'\")")

    database._server_rows = offline  # type: ignore[method-assign]
    with pytest.raises(DatabaseError, match="2003"):
        database.describe()


def test_old_import_is_marked_stale(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path, imported_at="2020-01-01T00:00:00Z")
    info = _database(path).describe()
    assert info.stale
    assert info.imported_at is not None
    assert info.imported_at.year == 2020
    assert "more than 8 days old" in info.idle_message()
