"""Browser destinations for one license. The choice comes from config, not the screen."""

from __future__ import annotations

import re

SITES = {
    "fcc": "FCC",
    "qrz": "QRZ",
    "radioid": "RadioID",
}

_CALL_SIGN = re.compile(r"^[A-Z0-9]{1,10}$")
_SYSTEM_ID = re.compile(r"^[0-9]{1,15}$")


def site_title(site: str) -> str:
    return SITES[site]


def license_url(site: str, call_sign: str, system_id: str) -> str | None:
    """A page for one license, or None when the value is not safe to put in a URL."""
    if site in {"qrz", "radioid"}:
        call = call_sign.strip().upper()
        if _CALL_SIGN.fullmatch(call) is None:
            return None
        if site == "qrz":
            return f"https://www.qrz.com/db/{call}"
        return f"https://radioid.net/database/search?callsign={call}"
    if site == "fcc":
        identifier = system_id.strip()
        if _SYSTEM_ID.fullmatch(identifier) is None:
            return None
        return f"https://wireless2.fcc.gov/UlsApp/UlsSearch/license.jsp?licKey={identifier}"
    return None
