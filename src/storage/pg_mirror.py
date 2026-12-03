"""Optional Postgres mirror for daily summaries.

Horizon keeps writing Markdown files under ``data/summaries`` as before; when
``DATABASE_URL`` is present this module also upserts each summary into
``horizon.summaries``. Any failure is logged and swallowed so a database
outage can never break the daily run.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def mirror_daily_summary(
    date: str,
    language: str,
    markdown: str,
    source: str = "file",
) -> bool:
    """Upsert one daily summary into Postgres. Returns True when written."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return False

    try:
        import psycopg
    except ImportError:
        logger.warning("DATABASE_URL set but psycopg is not installed; skipping mirror")
        return False

    try:
        with psycopg.connect(url, connect_timeout=15) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO horizon.summaries
                        (summary_date, language, markdown, source, updated_at)
                    VALUES (%s, %s, %s, %s, now())
                    ON CONFLICT (summary_date, language) DO UPDATE SET
                        markdown = excluded.markdown,
                        source = excluded.source,
                        updated_at = now()
                    """,
                    (date, language, markdown, source),
                )
            conn.commit()
        return True
    except Exception as exc:  # noqa: BLE001 - mirror must never break the run
        logger.warning(
            "Postgres mirror skipped for %s/%s: %s", date, language, exc
        )
        return False
