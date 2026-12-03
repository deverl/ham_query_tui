"""A tiny license file with the same tables the search reads."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE en (
    sys_id TEXT,
    call_sign TEXT,
    first_name TEXT,
    last_name TEXT,
    street_address TEXT,
    city TEXT,
    state TEXT,
    zip TEXT,
    frn TEXT
);
CREATE TABLE hd (
    sys_id TEXT,
    license_status TEXT
);
CREATE TABLE am (
    sys_id TEXT,
    operator_class TEXT,
    region_code TEXT
);
CREATE TABLE dmr (
    radio_id TEXT,
    call_sign TEXT
);
CREATE TABLE app_info (
    imported_at TEXT NOT NULL
);
"""

ROWS = (
    ("1001", "WD6BQX", "ARTHUR", "ARONSEN", "1501 JORDAN LN", "EMMETT", "ID", "83617", "0002436145", "A", "G", "7", None),
    ("1002", "KI7PSO", "TONY", "BARNINGHAM", "9734 BILL BURNS RD", "EMMETT", "ID", "83617", "0026822262", "A", "E", "7", "3229049"),
    ("1003", "N7ZZZ", "ZULU", "ARONSEN", "1 OLD RD", "EMMETT", "ID", "83617", "0000000001", "E", "T", "7", None),
)


def write_fixture(path: Path, imported_at: str = "2026-12-01T18:00:00Z") -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
        connection.execute("INSERT INTO app_info (imported_at) VALUES (?)", (imported_at,))
        for row in ROWS:
            (
                sys_id,
                call_sign,
                first_name,
                last_name,
                street,
                city,
                state,
                zip_code,
                frn,
                status,
                operator_class,
                region,
                dmr,
            ) = row
            connection.execute(
                """
                INSERT INTO en (
                    sys_id, call_sign, first_name, last_name, street_address, city, state, zip, frn
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (sys_id, call_sign, first_name, last_name, street, city, state, zip_code, frn),
            )
            connection.execute(
                "INSERT INTO hd (sys_id, license_status) VALUES (?, ?)",
                (sys_id, status),
            )
            connection.execute(
                "INSERT INTO am (sys_id, operator_class, region_code) VALUES (?, ?, ?)",
                (sys_id, operator_class, region),
            )
            if dmr:
                connection.execute(
                    "INSERT INTO dmr (radio_id, call_sign) VALUES (?, ?)",
                    (dmr, call_sign),
                )
        connection.commit()
    finally:
        connection.close()
