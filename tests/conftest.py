"""Shared test setup: one database connection for the whole test run.

Tests that need the database ask for the `engine` fixture. When
.streamlit/secrets.toml does not exist yet, those tests are skipped with a
note saying so, and the offline tests still run.
"""

from pathlib import Path

import pytest
from sqlalchemy import text

from dashboard import db

SECRETS = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"


@pytest.fixture(scope="session")
def engine():
    if not SECRETS.is_file():
        pytest.skip(
            "No .streamlit/secrets.toml yet: copy secrets.toml.example and fill it in"
        )
    eng = db.engine_from_secrets(SECRETS)
    yield eng
    eng.dispose()


def scalar(engine, sql: str, params: dict | None = None):
    """The single value an independent SQL query returns."""
    with engine.connect() as conn:
        return conn.execute(text(sql), params or {}).scalar_one()


def county_changes(engine) -> list[tuple[str, float]]:
    """(county, change in Jan 1 to Oct 30 sales, 2026 vs 2025), biggest drop first."""
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT c.county_name,
                   (SUM(CASE WHEN s.ordered_on BETWEEN '2026-01-01' AND '2026-10-30' THEN s.sale_dollars ELSE 0 END)
                    - SUM(CASE WHEN s.ordered_on BETWEEN '2025-01-01' AND '2025-10-30' THEN s.sale_dollars ELSE 0 END))::float8
            FROM sales s JOIN store st USING (store_no) JOIN county c USING (county_fips)
            WHERE s.ordered_on >= '2025-01-01'
            GROUP BY c.county_name ORDER BY 2
        """)).all()
    return [(name, change) for name, change in rows]
