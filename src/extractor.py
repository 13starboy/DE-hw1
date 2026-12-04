import logging
import time

import requests
from psycopg2.extras import execute_values

log = logging.getLogger(__name__)

API_URL = "https://rickandmortyapi.com/api/character"

REQUEST_DELAY_SEC = 0.6
MAX_RETRIES = 5
BACKOFF_BASE_SEC = 2


def _get_with_retry(url: str, params: dict) -> dict:
    """GET с повтором при 429/5xx и экспоненциальной задержкой."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code == 429 or 500 <= resp.status_code < 600:
                if attempt == MAX_RETRIES:
                    resp.raise_for_status()
                wait = BACKOFF_BASE_SEC ** attempt
                log.warning(
                    "GET %s %s -> %s, retry %d/%d in %ds",
                    url, params, resp.status_code, attempt, MAX_RETRIES, wait,
                )
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            if attempt == MAX_RETRIES:
                raise
            wait = BACKOFF_BASE_SEC ** attempt
            log.warning("GET %s %s failed (%s), retry %d/%d in %ds",
                        url, params, e, attempt, MAX_RETRIES, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def fetch_characters() -> list[dict]:
    data = _get_with_retry(API_URL, {"page": 1})
    total_pages = data["info"]["pages"]

    all_chars = list(data["results"])
    log.info("Extracted page 1/%d, total so far %d", total_pages, len(all_chars))

    for page in range(2, total_pages + 1):
        time.sleep(REQUEST_DELAY_SEC)
        page_data = _get_with_retry(API_URL, {"page": page})
        all_chars.extend(page_data.get("results", []))
        log.info("Extracted page %d/%d, total so far %d",
                 page, total_pages, len(all_chars))

    log.info("Extracted %d characters from API", len(all_chars))
    return all_chars


def transform_to_rows(characters: list[dict]) -> list[tuple]:
    rows = []
    for c in characters:
        if not c.get("id"):
            continue
        origin = c.get("origin") or {}
        rows.append((
            int(c["id"]),
            c.get("name"),
            c.get("status"),
            c.get("species"),
            c.get("gender"),
            origin.get("name"),
        ))
    log.info("Transformed %d rows", len(rows))
    return rows


def load_to_stg(cur, rows: list[tuple], batch_id: str) -> None:
    cur.execute("DELETE FROM stg.characters_raw WHERE batch_id = %s;", (batch_id,))
    execute_values(
        cur,
        """
        INSERT INTO stg.characters_raw
            (batch_id, id, name, status, species, gender, origin_name)
        VALUES %s
        """,
        [(batch_id, *r) for r in rows],
    )
    log.info("Appended %d rows to stg.characters_raw (batch_id=%s)", len(rows), batch_id)