import sqlite3
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import _parse_cors_origins
from app.db.database import set_sqlite_pragma


def test_cors_defaults_are_explicit_local_origins():
    origins = _parse_cors_origins(None)

    assert origins == ["http://localhost:3000", "http://127.0.0.1:3000"]
    assert "*" not in origins


def test_cors_origins_accept_json_and_comma_separated_values():
    assert _parse_cors_origins("https://one.example, https://two.example") == [
        "https://one.example",
        "https://two.example",
    ]
    assert _parse_cors_origins('["https://one.example"]') == ["https://one.example"]


def test_cors_origins_reject_invalid_json_shape():
    with pytest.raises(ValueError):
        _parse_cors_origins('{"origin": "https://example.com"}')


def test_sqlite_pragma_listener_ignores_non_sqlite_connections():
    connection = Mock()

    set_sqlite_pragma(connection, None)

    connection.cursor.assert_not_called()


def test_sqlite_pragma_listener_configures_sqlite_connection():
    connection = sqlite3.connect(":memory:")
    try:
        set_sqlite_pragma(connection, None)
        synchronous = connection.execute("PRAGMA synchronous").fetchone()[0]
        assert synchronous == 1  # NORMAL
    finally:
        connection.close()
