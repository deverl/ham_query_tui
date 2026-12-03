"""One license row, plus the text forms used for copy, export, and filtering."""

from __future__ import annotations

from dataclasses import dataclass

from rich.text import Text

from ham_query_tui.codes import class_title, status_title
from ham_query_tui.titlecase import apply_title_case

CSV_HEADER = (
    "Call Sign",
    "First Name",
    "Last Name",
    "Street Address",
    "City",
    "State",
    "ZIP",
    "Operator Class",
    "License Status",
    "FRN",
    "Region Code",
    "DMR ID",
)

COLUMN_KEYS = (
    "call_sign",
    "first_name",
    "last_name",
    "street_address",
    "city",
    "state",
    "zip",
    "operator_class",
    "license_status",
    "frn",
    "region_code",
    "dmr_id",
)

COLUMN_LABELS = {
    "call_sign": "Call Sign",
    "first_name": "First Name",
    "last_name": "Last Name",
    "street_address": "Street Address",
    "city": "City",
    "state": "State",
    "zip": "ZIP",
    "operator_class": "Operator Class",
    "license_status": "License Status",
    "frn": "FRN",
    "region_code": "Region Code",
    "dmr_id": "DMR ID",
}

COLUMN_WIDTHS = {
    "call_sign": 10,
    "first_name": 14,
    "last_name": 16,
    "street_address": 28,
    "city": 16,
    "state": 5,
    "zip": 12,
    "operator_class": 16,
    "license_status": 22,
    "frn": 12,
    "region_code": 12,
    "dmr_id": 10,
}


@dataclass(frozen=True)
class LicenseRecord:
    call_sign: str
    first_name: str
    last_name: str
    street_address: str
    city: str
    state: str
    zip: str
    operator_class: str
    license_status: str
    frn: str
    region_code: str
    dmr_id: str
    system_id: str

    @property
    def operator_class_name(self) -> str:
        return class_title(self.operator_class)

    @property
    def license_status_name(self) -> str:
        return status_title(self.license_status)

    def matches(self, query: str) -> bool:
        """Case-insensitive match against every shown value, plus the one-letter codes."""
        needle = query.strip().lower()
        if not needle:
            return True
        fields = (
            self.call_sign,
            self.first_name,
            self.last_name,
            self.street_address,
            self.city,
            self.state,
            self.zip,
            self.operator_class,
            self.operator_class_name,
            self.license_status,
            self.license_status_name,
            self.frn,
            self.region_code,
            self.dmr_id,
        )
        return any(needle in field.lower() for field in fields)

    def columns(self) -> list[str]:
        return [
            self.call_sign,
            self.first_name,
            self.last_name,
            self.street_address,
            self.city,
            self.state,
            self.zip,
            self.operator_class_name,
            self.license_status_name,
            self.frn,
            self.region_code,
            self.dmr_id,
        ]

    def sort_value(self, key: str) -> str:
        if key == "operator_class":
            return self.operator_class_name
        if key == "license_status":
            return self.license_status_name
        return str(getattr(self, key))

    def cells(self) -> tuple[object, ...]:
        rendered: list[object] = []
        for key, value in zip(COLUMN_KEYS, self.columns(), strict=True):
            if key == "license_status" and self.license_status != "A":
                rendered.append(Text(value, style="dim"))
            elif key == "dmr_id" and not self.dmr_id:
                rendered.append(Text("-", style="dim"))
            elif key == "dmr_id":
                rendered.append(value)
            else:
                rendered.append(value)
        return tuple(rendered)

    def tab_separated(self) -> str:
        return "\t".join(self.columns())


def record_from_row(row: dict[str, str], *, title_case: bool) -> LicenseRecord:
    def value(name: str) -> str:
        return (row.get(name) or "").strip()

    def shape(text: str) -> str:
        return apply_title_case(text) if title_case else text

    return LicenseRecord(
        call_sign=value("call_sign"),
        first_name=shape(value("first_name")),
        last_name=shape(value("last_name")),
        street_address=shape(value("street_address")),
        city=shape(value("city")),
        state=value("state"),
        zip=value("zip_code"),
        operator_class=value("operator_class"),
        license_status=value("license_status"),
        frn=value("frn"),
        region_code=value("region_code"),
        dmr_id=value("dmr_id"),
        system_id=value("sys_id"),
    )


def copy_text(records: list[LicenseRecord]) -> str:
    header = "\t".join(CSV_HEADER)
    return "\n".join([header, *(record.tab_separated() for record in records)])


def csv_text(records: list[LicenseRecord]) -> str:
    lines = [",".join(csv_field(field) for field in CSV_HEADER)]
    lines.extend(",".join(csv_field(field) for field in record.columns()) for record in records)
    return "\n".join(lines) + "\n"


def csv_field(value: str) -> str:
    if any(character in value for character in ",\"\n\r"):
        return '"' + value.replace('"', '""') + '"'
    return value
