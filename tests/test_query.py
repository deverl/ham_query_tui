from ham_query_tui.query import LicenseQuery, like_prefix, statement_for


def test_blank_query_is_rejected():
    query = LicenseQuery(
        call_sign="  ",
        first_name="",
        last_name="",
        city="",
        state="",
        statuses=frozenset({"A"}),
        classes=frozenset({"E"}),
        title_case=True,
    )
    assert query.has_criteria is False
    assert statement_for(query) is None


def test_call_sign_is_exact_and_filters_follow_the_mac_app():
    query = LicenseQuery(
        call_sign=" wd6bqx ",
        statuses=frozenset({"A"}),
        classes=frozenset({"G", "E"}),
    )
    statement = statement_for(query)
    assert statement is not None
    assert "en.call_sign = ?" in statement.sql
    assert "hd.license_status IN (?)" in statement.sql
    assert "am.operator_class IN (?, ?)" in statement.sql
    assert "IFNULL(dmr.radio_id, '') AS dmr_id" in statement.sql
    assert "LEFT JOIN dmr ON dmr.call_sign = en.call_sign" in statement.sql
    assert "ORDER BY en.last_name ASC, en.first_name ASC" in statement.sql
    assert statement.parameters == ("WD6BQX", "A", "E", "G")


def test_postgres_search_uses_numbered_placeholders():
    query = LicenseQuery(
        call_sign="w7dns",
        first_name="Jo_n",
        statuses=frozenset({"A"}),
        classes=frozenset(),
    )
    statement = statement_for(query, "postgres")
    assert statement is not None
    assert "en.call_sign = $1" in statement.sql
    assert "en.first_name ILIKE $2 ESCAPE '!'" in statement.sql
    assert "COALESCE(dmr.radio_id, '') AS dmr_id" in statement.sql
    assert "IFNULL" not in statement.sql
    assert statement.parameters == ("W7DNS", "Jo!_n%", "A")


def test_names_and_city_are_literal_prefixes():
    query = LicenseQuery(
        first_name="Jo_n",
        city="100%",
        state="id",
        statuses=frozenset(),
        classes=frozenset(),
        title_case=False,
    )
    statement = statement_for(query)
    assert statement is not None
    where = statement.sql.split("WHERE ", 1)[1]
    assert statement.parameters == ("Jo!_n%", "100!%%", "ID")
    assert "ESCAPE '!'" in where
    assert "license_status" not in where
    assert "operator_class" not in where


def test_mysql_casts_the_system_id_as_char():
    query = LicenseQuery(call_sign="W1AW", statuses=frozenset(), classes=frozenset())
    sqlite_statement = statement_for(query)
    mysql_statement = statement_for(query, "mysql")
    assert sqlite_statement is not None and mysql_statement is not None
    assert "CAST(hd.sys_id AS TEXT) AS sys_id" in sqlite_statement.sql
    assert "CAST(hd.sys_id AS CHAR) AS sys_id" in mysql_statement.sql
    assert "AS TEXT" not in mysql_statement.sql


def test_like_prefix_escapes_the_escape_character():
    assert like_prefix("A!B") == "A!!B%"


def test_default_classes_are_applied_in_catalog_order():
    statement = statement_for(LicenseQuery(call_sign="W1AW"))
    assert statement is not None
    assert statement.parameters == ("W1AW", "A", "A", "E", "G", "N", "P", "T")
    assert "hd.license_status IN (?)" in statement.sql
    assert "am.operator_class IN (?, ?, ?, ?, ?, ?)" in statement.sql
