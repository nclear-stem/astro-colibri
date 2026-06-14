"""HTTP client for fetching events from the Astro-COLIBRI API."""

import asyncio
import os
from datetime import datetime, timedelta, timezone

import aiohttp
import requests


URL = "https://astro-colibri.science"
"""Base URL for the Astro-COLIBRI API."""


def get_uid(uid: str | None = None) -> str:
    """Resolve the COLIBRI UID from argument or environment variable."""
    resolved_uid = uid or os.getenv("COLIBRI_UID")

    if not resolved_uid:
        raise ValueError("COLIBRI_UID not set")

    return resolved_uid


def validate_uid(uid: str, timeout: int = 15) -> tuple[bool, str]:
    """Validate a UID by making a test request to the API (sync). Returns (is_valid, message)."""
    try:
        fetch_latest(days=1, uid=uid, timeout=timeout)
        return True, "UID validated"
    except requests.HTTPError as error:
        response = error.response
        detail = response.text if response is not None else str(error)
        return False, f"UID rejected by Astro-COLIBRI: {detail}"
    except requests.RequestException as error:
        return True, f"Could not reach Astro-COLIBRI for validation; continuing with local cache. {error}"


async def async_validate_uid(uid: str, timeout: int = 15) -> tuple[bool, str]:
    """Validate a UID by making a test request to the API (async). Returns (is_valid, message)."""
    try:
        await async_fetch_latest(days=1, uid=uid, timeout=timeout)
        return True, "UID validated"
    except aiohttp.ClientResponseError as error:
        return False, f"UID rejected by Astro-COLIBRI: {error.status}"
    except (aiohttp.ClientError, asyncio.TimeoutError) as error:
        return True, f"Could not reach Astro-COLIBRI for validation; continuing with local cache. {error}"


def make_field_filter(field: str, value: str) -> dict:
    """Build a field equality filter dict for the API payload."""
    return {
        "type": "FieldSpecification",
        "operation": "==",
        "field": field,
        "typeField": "string",
        "value": value,
        "isActivated": True,
        "defaultState": False,
        "arrayIndex": None,
    }


def combine_filters(filters: list[dict]) -> dict | None:
    """Combine multiple filter dicts into a single AndSpecification, or return None."""
    if not filters:
        return None

    if len(filters) == 1:
        return filters[0]

    return {
        "type": "AndSpecification",
        "specs": filters,
        "isActivated": True,
        "defaultState": False,
    }


def _build_payload(
    days: int,
    event_type: str | None,
    observatory: str | None,
    instrument: str | None,
    uid: str | None,
) -> dict:
    """Construct the JSON payload for the latest_transients API request."""
    now = datetime.now(timezone.utc)
    past = now - timedelta(days=days)

    payload: dict = {
        "uid": get_uid(uid),
        "time_range": {
            "min": past.isoformat(),
            "max": now.isoformat(),
        },
    }

    filters = []

    if event_type:
        filters.append(make_field_filter("type", event_type))

    if observatory:
        filters.append(make_field_filter("observatory", observatory))

    if instrument:
        filters.append(make_field_filter("instrument", instrument))

    filter_spec = combine_filters(filters)

    if filter_spec:
        payload["filter"] = filter_spec

    return payload


def fetch_latest(
    days: int = 1,
    event_type: str | None = None,
    observatory: str | None = None,
    instrument: str | None = None,
    uid: str | None = None,
    timeout: int = 30,
) -> list[dict]:
    """Fetch the latest transients from Astro-COLIBRI as a list of raw dicts (sync)."""
    payload = _build_payload(days, event_type, observatory, instrument, uid)

    response = requests.post(
        f"{URL}/latest_transients",
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()

    return response.json().get("voevents", [])


def cone_search(
    ra: float,
    dec: float,
    radius: float,
    days: int = 365,
    uid: str | None = None,
    timeout: int = 30,
) -> list[dict]:
    """Search for events within a cone region on the sky. Returns a list of raw dicts."""
    now = datetime.now(timezone.utc)
    past = now - timedelta(days=days)
    payload: dict = {
        "uid": get_uid(uid),
        "time_range": {
            "min": past.isoformat(),
            "max": now.isoformat(),
        },
        "properties": {
            "position": {
                "ra": ra,
                "dec": dec,
            },
            "radius": radius,
        },
    }
    response = requests.post(
        f"{URL}/cone_search",
        json=payload,
        timeout=timeout,
    )
    try:
        response.raise_for_status()
    except requests.HTTPError:
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:500]}")
    return response.json().get("voevents", [])


async def async_fetch_latest(
    days: int = 1,
    event_type: str | None = None,
    observatory: str | None = None,
    instrument: str | None = None,
    uid: str | None = None,
    timeout: int = 30,
) -> list[dict]:
    """Fetch the latest transients from Astro-COLIBRI (async)."""
    payload = _build_payload(days, event_type, observatory, instrument, uid)

    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{URL}/latest_transients",
            json=payload,
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as response:
            response.raise_for_status()
            data = await response.json()
            return data.get("voevents", [])
