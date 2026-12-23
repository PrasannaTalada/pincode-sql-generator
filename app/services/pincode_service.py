import asyncio
import json
import sqlite3
import threading
from datetime import datetime, timezone

import httpx

import config


class PostalApiError(RuntimeError):
    pass


class PincodeCache:
    """Persistent cache so interrupted jobs do not repeat successful calls."""

    def __init__(self, database_path=config.CACHE_DATABASE):
        self._connection = sqlite3.connect(database_path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._connection:
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS pincode_responses (
                    pincode TEXT PRIMARY KEY,
                    records_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL
                )
                """
            )

    def get(self, pincode):
        with self._lock:
            row = self._connection.execute(
                "SELECT records_json FROM pincode_responses WHERE pincode = ?",
                (pincode,),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def set(self, pincode, records):
        with self._lock, self._connection:
            self._connection.execute(
                """
                INSERT INTO pincode_responses (pincode, records_json, fetched_at)
                VALUES (?, ?, ?)
                ON CONFLICT (pincode) DO UPDATE SET
                    records_json = excluded.records_json,
                    fetched_at = excluded.fetched_at
                """,
                (
                    pincode,
                    json.dumps(records, ensure_ascii=False),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def close(self):
        with self._lock:
            self._connection.close()


def _retry_delay(response, attempt):
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                pass
    return min(2**attempt, 30)


def _parse_records(payload, pincode):
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], dict):
        raise PostalApiError("Postal API returned an invalid JSON structure")

    result = payload[0]
    if result.get("Status") != "Success":
        return []

    post_offices = result.get("PostOffice")
    if not isinstance(post_offices, list):
        raise PostalApiError("Postal API returned an invalid PostOffice value")

    records = []
    for office in post_offices:
        if not isinstance(office, dict):
            continue

        name = str(office.get("Name") or "").strip()
        state = str(office.get("State") or "").strip()
        district = str(office.get("District") or "").strip()
        if not all((name, state, district)):
            continue

        records.append(
            {
                "pincode": pincode,
                "name": name,
                "state": state,
                "district": district,
            }
        )
    return records


async def get_pincode_details(pincode, client=None, cache=None):
    cached = cache.get(pincode) if cache else None
    if cached is not None:
        return cached

    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(
            timeout=config.POSTAL_API_TIMEOUT_SECONDS,
            follow_redirects=True,
        )

    last_error = None
    try:
        for attempt in range(config.POSTAL_API_MAX_RETRIES):
            response = None
            try:
                if config.POSTAL_API_REQUEST_DELAY_SECONDS:
                    await asyncio.sleep(config.POSTAL_API_REQUEST_DELAY_SECONDS)

                response = await client.get(
                    f"{config.POSTAL_API_BASE_URL}/{pincode}",
                    headers={
                        "User-Agent": "Bringex-Pincode-Importer/2.0",
                        "Accept": "application/json",
                    },
                )

                if response.status_code == 429 or response.status_code >= 500:
                    raise PostalApiError(
                        f"Postal API returned HTTP {response.status_code}"
                    )
                response.raise_for_status()

                try:
                    records = _parse_records(response.json(), pincode)
                except (ValueError, json.JSONDecodeError) as error:
                    raise PostalApiError("Postal API returned invalid JSON") from error

                if cache:
                    cache.set(pincode, records)
                return records
            except (httpx.RequestError, PostalApiError) as error:
                last_error = error
                if attempt == config.POSTAL_API_MAX_RETRIES - 1:
                    break
                await asyncio.sleep(_retry_delay(response, attempt))
            except httpx.HTTPStatusError as error:
                raise PostalApiError(
                    f"Postal API rejected {pincode} with HTTP {error.response.status_code}"
                ) from error
    finally:
        if owns_client:
            await client.aclose()

    raise PostalApiError(
        f"Could not fetch {pincode} after {config.POSTAL_API_MAX_RETRIES} attempts: "
        f"{last_error}"
    )
