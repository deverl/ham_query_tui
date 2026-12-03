"""License search SQL. Call sign and state are exact. Name and city are prefixes.

This is the Ham Radio Lookup query without FRN or DMR ID predicates. Those values
are still returned, so the results table can show them.
"""

from __future__ import annotations

from dataclasses import dataclass

from ham_query_tui.codes import ALL_CLASS_CODES, LICENSE_STATUSES, OPERATOR_CLASSES


@dataclass(frozen=True)
class LicenseQuery:
    call_sign: str = ""
    first_name: str = ""
    last_name: str = ""
    city: str = ""
    state: str = ""
    statuses: frozenset[str] = frozenset({"A"})
    classes: frozenset[str] = ALL_CLASS_CODES
    title_case: bool = True

    @property
    def has_criteria(self) -> bool:
        return any(
            _trimmed(value)
            for value in (self.call_sign, self.first_name, self.last_name, self.city, self.state)
        )


@dataclass(frozen=True)
class SQLStatement:
    sql: str
    parameters: tuple[str, ...]


def statement_for(query: LicenseQuery, engine: str = "sqlite") -> SQLStatement | None:
    call_sign = _trimmed(query.call_sign).upper()
    first_name = _trimmed(query.first_name)
    last_name = _trimmed(query.last_name)
    city = _trimmed(query.city)
    state = _trimmed(query.state).upper()
    if not any((call_sign, first_name, last_name, city, state)):
        return None

    postgres = engine == "postgres"
    like = "ILIKE" if postgres else "LIKE"
    null_function = "COALESCE" if postgres else "IFNULL"
    index = 0

    def mark() -> str:
        nonlocal index
        index += 1
        return f"${index}" if postgres else "?"

    clauses: list[str] = []
    parameters: list[str] = []

    def add(clause: str, *values: str) -> None:
        clauses.append(clause)
        parameters.extend(values)

    if call_sign:
        add(f"en.call_sign = {mark()}", call_sign)
    if first_name:
        add(f"en.first_name {like} {mark()}{_LIKE_ESCAPE}", like_prefix(first_name))
    if last_name:
        add(f"en.last_name {like} {mark()}{_LIKE_ESCAPE}", like_prefix(last_name))
    if city:
        add(f"en.city {like} {mark()}{_LIKE_ESCAPE}", like_prefix(city))
    if state:
        add(f"en.state = {mark()}", state)

    statuses = [item.code for item in LICENSE_STATUSES if item.code in query.statuses]
    if statuses:
        add(
            f"hd.license_status IN ({', '.join(mark() for _ in statuses)})",
            *statuses,
        )

    classes = [item.code for item in OPERATOR_CLASSES if item.code in query.classes]
    if classes:
        add(
            f"am.operator_class IN ({', '.join(mark() for _ in classes)})",
            *classes,
        )

    system_id = "CAST(hd.sys_id AS CHAR)" if engine == "mysql" else "CAST(hd.sys_id AS TEXT)"
    where = "\n  AND ".join(clauses)
    sql = f"""
SELECT en.call_sign AS call_sign,
       en.first_name AS first_name,
       en.last_name AS last_name,
       en.street_address AS street_address,
       en.city AS city,
       en.state AS state,
       en.zip AS zip_code,
       am.operator_class AS operator_class,
       hd.license_status AS license_status,
       en.frn AS frn,
       am.region_code AS region_code,
       {null_function}(dmr.radio_id, '') AS dmr_id,
       {system_id} AS sys_id
FROM en
JOIN hd ON hd.sys_id = en.sys_id
JOIN am ON am.sys_id = en.sys_id
LEFT JOIN dmr ON dmr.call_sign = en.call_sign
WHERE {where}
ORDER BY en.last_name ASC, en.first_name ASC
""".strip()
    return SQLStatement(sql, tuple(parameters))


def like_prefix(value: str) -> str:
    """Prefix match with `%` and `_` treated as ordinary characters."""
    escaped: list[str] = []
    for character in value:
        if character in {"!", "%", "_"}:
            escaped.append("!")
        escaped.append(character)
    escaped.append("%")
    return "".join(escaped)


def _trimmed(value: str) -> str:
    return value.strip()


_LIKE_ESCAPE = " ESCAPE '!'"
