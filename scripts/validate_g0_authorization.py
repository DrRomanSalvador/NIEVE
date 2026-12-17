#!/usr/bin/env python3
"""Validate the owner authorization gate before any production secret is read."""
from __future__ import annotations

import os
import unicodedata
from datetime import date, datetime, timezone


AUTHORIZED_OWNER = "Román Iglesias Salvador"
VALID_MODES = {"AUTONOMO", "APROBACION_1_CLIC"}
VALID_STATIONS = {"FORMIGAL", "PANTICOSA"}


def normalize_owner(value: str) -> str:
    """Compare names case-insensitively and without Unicode accent differences."""
    decomposed = unicodedata.normalize("NFKD", value.strip().casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def validate_g0(
    owner: str,
    issued_text: str,
    expires_text: str,
    mode: str,
    station: str,
    *,
    today: date | None = None,
) -> None:
    if normalize_owner(owner) != normalize_owner(AUTHORIZED_OWNER):
        raise ValueError("G0 rejected: owner does not match the authorized owner")
    issued = date.fromisoformat(issued_text)
    expires = date.fromisoformat(expires_text)
    current = today or datetime.now(timezone.utc).date()
    if any(char in owner + station for char in "[]"):
        raise ValueError("G0 rejected: placeholder brackets are not valid values")
    if expires < issued or (expires - issued).days > 7:
        raise ValueError("G0 rejected: expiry must be within seven days of authorization")
    if issued > current or expires < current:
        raise ValueError("G0 rejected: authorization date is future or expired")
    if mode.strip() not in VALID_MODES:
        raise ValueError("G0 rejected: invalid mode")
    if station.strip().upper() not in VALID_STATIONS:
        raise ValueError("G0 rejected: select one station per execution")


def main() -> int:
    try:
        validate_g0(
            os.environ["G0_OWNER"],
            os.environ["G0_DATE"],
            os.environ["G0_EXPIRES"],
            os.environ["G0_MODE"],
            os.environ["G0_STATION"],
        )
    except (KeyError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    print("G0_VALID")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
