"""Read the license database the macOS app creates. This program does not build it."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ham_query_tui.config import AppConfig, ServerSettings
from ham_query_tui.query import LicenseQuery, statement_for
from ham_query_tui.records import LicenseRecord, record_from_row

MAXIMUM_AGE = timedelta(days=8)


class DatabaseError(Exception):
    """The license database could not be read."""


@dataclass(frozen=True)
class DatabaseInfo:
    location: str
    missing: bool = False
    imported_at: datetime | None = None

    @property
    def stale(self) -> bool:
        if self.imported_at is None:
            return False
        return datetime.now(timezone.utc) - self.imported_at > MAXIMUM_AGE

    @property
    def imported_label(self) -> str:
        if self.imported_at is None:
            return ""
        local = self.imported_at.astimezone()
        hour = local.strftime("%I").lstrip("0")
        return f"{local.strftime('%b')} {local.day}, {local.year} {hour}:{local.strftime('%M %p')}"

    def idle_message(self) -> str:
        if self.missing:
            return f"The license database has not been created ({self.location})."
        if self.stale and self.imported_label:
            return (
                f"Database imported {self.imported_label}. "
                "It is more than 8 days old. Search still works."
            )
        if self.imported_label:
            return f"Database imported {self.imported_label}. Enter a call sign, name, city, or state."
        return f"{self.location}. Enter a call sign, name, city, or state."


class LicenseDatabase:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def describe(self) -> DatabaseInfo:
        if self.config.engine == "sqlite":
            return self._describe_sqlite()
        return self._describe_server()

    def search(self, query: LicenseQuery) -> list[LicenseRecord]:
        statement = statement_for(query, self.config.engine)
        if statement is None:
            return []
        rows = self._rows(statement.sql, statement.parameters)
        return [record_from_row(row, title_case=query.title_case) for row in rows]

    def _describe_sqlite(self) -> DatabaseInfo:
        path = self.config.sqlite_path
        if not path.is_file():
            return DatabaseInfo(str(path), missing=True)
        try:
            rows = _sqlite_rows(path, "SELECT imported_at FROM app_info LIMIT 1", ())
        except DatabaseError:
            return DatabaseInfo(str(path))
        imported = parse_imported(rows[0]["imported_at"]) if rows else None
        return DatabaseInfo(str(path), imported_at=imported)

    def _describe_server(self) -> DatabaseInfo:
        settings = self._require_server()
        try:
            rows = self._server_rows(settings, "SELECT imported_at FROM app_info LIMIT 1", ())
        except DatabaseError as exc:
            # Ham Radio Lookup records the import time only in the SQLite file.
            # MySQL and PostgreSQL have the license tables and no app_info table.
            if _missing_app_info(exc):
                return DatabaseInfo(self.config.location_label)
            raise
        imported = parse_imported(rows[0].get("imported_at", "")) if rows else None
        return DatabaseInfo(self.config.location_label, imported_at=imported)

    def _rows(self, sql: str, parameters: tuple[str, ...]) -> list[dict[str, str]]:
        if self.config.engine == "sqlite":
            path = self.config.sqlite_path
            if not path.is_file():
                raise DatabaseError(f"The license database has not been created ({path}).")
            return _sqlite_rows(path, sql, parameters)
        return self._server_rows(self._require_server(), sql, parameters)

    def _require_server(self) -> ServerSettings:
        settings = self.config.server.normalized()
        if not settings.host:
            raise DatabaseError("Enter a database host.")
        if not 1 <= settings.port <= 65535:
            raise DatabaseError("Port must be between 1 and 65535.")
        if not settings.database:
            raise DatabaseError("Enter a database name.")
        if not settings.username:
            raise DatabaseError("Enter a database username.")
        return settings

    def _server_rows(
        self,
        settings: ServerSettings,
        sql: str,
        parameters: tuple[str, ...],
    ) -> list[dict[str, str]]:
        if self.config.engine == "postgres":
            return _postgres_rows(settings, sql, parameters)
        return _mysql_rows(settings, sql, parameters)


def parse_imported(value: str) -> datetime | None:
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _sqlite_rows(path: Path, sql: str, parameters: tuple[str, ...]) -> list[dict[str, str]]:
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=3)
    except sqlite3.Error as exc:
        raise DatabaseError(f"SQLite: {exc}") from exc
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 3000")
        cursor = connection.execute(sql, parameters)
        return [_normalize(dict(row)) for row in cursor]
    except sqlite3.Error as exc:
        raise DatabaseError(f"SQLite: {exc}") from exc
    finally:
        connection.close()


def _mysql_rows(
    settings: ServerSettings,
    sql: str,
    parameters: tuple[str, ...],
) -> list[dict[str, str]]:
    try:
        import pymysql
        from pymysql.cursors import DictCursor
    except ImportError as exc:
        raise DatabaseError(
            "MySQL support is not installed. Run: pip install 'ham-query-tui[mysql]'"
        ) from exc
    try:
        connection = pymysql.connect(
            host=settings.host,
            port=settings.port,
            user=settings.username,
            password=settings.password,
            database=settings.database,
            charset="utf8mb4",
            connect_timeout=5,
            read_timeout=60,
            cursorclass=DictCursor,
        )
    except pymysql.Error as exc:
        raise DatabaseError(f"MySQL: {exc}") from exc
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql.replace("?", "%s"), parameters)
            fetched = cursor.fetchall()
    except pymysql.Error as exc:
        raise DatabaseError(f"MySQL: {exc}") from exc
    finally:
        connection.close()
    return [_normalize(row) for row in fetched]


def _postgres_rows(
    settings: ServerSettings,
    sql: str,
    parameters: tuple[str, ...],
) -> list[dict[str, str]]:
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise DatabaseError(
            "PostgreSQL support is not installed. Run: pip install 'ham-query-tui[postgres]'"
        ) from exc
    translated = _POSTGRES_PLACEHOLDER.sub("%s", sql)
    try:
        connection = psycopg.connect(
            host=settings.host,
            port=settings.port,
            user=settings.username,
            password=settings.password,
            dbname=settings.database,
            connect_timeout=5,
            row_factory=dict_row,
        )
    except psycopg.Error as exc:
        raise DatabaseError(f"PostgreSQL: {exc}") from exc
    try:
        with connection.cursor() as cursor:
            cursor.execute(translated, parameters)
            fetched = cursor.fetchall()
    except psycopg.Error as exc:
        raise DatabaseError(f"PostgreSQL: {exc}") from exc
    finally:
        connection.close()
    return [_normalize(row) for row in fetched]


def _missing_app_info(exc: DatabaseError) -> bool:
    text = str(exc)
    if "app_info" not in text:
        return False
    lowered = text.lower()
    return "1146" in text or "42p01" in lowered or "does not exist" in lowered or "doesn't exist" in lowered


def _normalize(row: dict[object, object]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key, value in row.items():
        text = "" if value is None else str(value).strip()
        normalized[str(key).lower()] = text
    return normalized


_POSTGRES_PLACEHOLDER = re.compile(r"\$\d+")
