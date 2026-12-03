"""FCC amateur license status and operator class codes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Code:
    code: str
    title: str


# Declaration order matches the macOS app, which is also the SQL parameter order.
LICENSE_STATUSES: tuple[Code, ...] = (
    Code("A", "Active"),
    Code("C", "Canceled"),
    Code("E", "Expired"),
    Code("L", "Pending Legal Status"),
    Code("P", "Parent Station Canceled"),
    Code("T", "Terminated"),
    Code("X", "Term Pending"),
)

OPERATOR_CLASSES: tuple[Code, ...] = (
    Code("A", "Advanced"),
    Code("E", "Amateur Extra"),
    Code("G", "General"),
    Code("N", "Novice"),
    Code("P", "Technician Plus"),
    Code("T", "Technician"),
)

STATUS_TITLES = {item.code: item.title for item in LICENSE_STATUSES}
CLASS_TITLES = {item.code: item.title for item in OPERATOR_CLASSES}
ALL_STATUS_CODES = frozenset(STATUS_TITLES)
ALL_CLASS_CODES = frozenset(CLASS_TITLES)


def status_title(code: str) -> str:
    return STATUS_TITLES.get(code, code)


def class_title(code: str) -> str:
    return CLASS_TITLES.get(code, code)
