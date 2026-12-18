"""One short-lived direct connection per request; context commits or rolls back."""
import psycopg
from psycopg.rows import dict_row


def connect(url: str):
    return psycopg.connect(url, row_factory=dict_row, connect_timeout=10,
                           prepare_threshold=None)
