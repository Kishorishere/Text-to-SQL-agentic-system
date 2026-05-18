import psycopg2
import psycopg2.extras
from .config import DB_CONFIG

_SCHEMA_CACHE = None


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def fetch_schema():
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is not None:
        return _SCHEMA_CACHE
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
            ORDER BY table_name, ordinal_position
        """)
        schema = {}
        for t, c in cur.fetchall():
            schema.setdefault(t, []).append(c)
        _SCHEMA_CACHE = schema
        return schema
    finally:
        conn.close()


def execute_sql(sql: str):
    conn = get_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = [list(r) for r in cur.fetchall()]
        return cols, rows
    finally:
        conn.close()
