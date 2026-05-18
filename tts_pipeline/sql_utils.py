import re
from .database import fetch_schema

_SQL_KEYWORDS = frozenset({
    'SELECT', 'FROM', 'WHERE', 'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL',
    'AS', 'ON', 'JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER', 'FULL', 'CROSS',
    'GROUP', 'BY', 'ORDER', 'ASC', 'DESC', 'HAVING', 'LIMIT', 'OFFSET',
    'DISTINCT', 'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'ROUND', 'COALESCE',
    'CAST', 'CASE', 'WHEN', 'THEN', 'ELSE', 'END', 'EXISTS', 'UNION', 'ALL',
    'ANY', 'SOME', 'LIKE', 'BETWEEN', 'TRUE', 'FALSE', 'ROW',
    'INSERT', 'UPDATE', 'DELETE', 'SET', 'INTO', 'VALUES',
    'EXCEPT', 'INTERSECT', 'OVER', 'PARTITION', 'WINDOW',
    'TABLESAMPLE', 'SYSTEM', 'BERNOULLI', 'NATURAL', 'USING',
    'WITH', 'RECURSIVE', 'RETURNING', 'FETCH', 'NEXT', 'ROWS', 'ONLY',
    'TABLE', 'CREATE', 'DROP', 'ALTER', 'ADD', 'COLUMN',
    'PRIMARY', 'KEY', 'REFERENCES', 'FOREIGN', 'CONSTRAINT',
    'INDEX', 'UNIQUE', 'CHECK', 'DEFAULT',
    'NUMERIC', 'INTEGER', 'SMALLINT', 'BIGINT', 'VARCHAR', 'CHAR',
    'TEXT', 'BOOLEAN', 'DATE', 'TIMESTAMP', 'FLOAT', 'DOUBLE', 'PRECISION',
    'DECIMAL', 'SERIAL', 'BIGSERIAL',
    'BEGIN', 'COMMIT', 'ROLLBACK', 'GRANT', 'REVOKE',
})


def quote_sql(sql: str) -> str:
    schema = fetch_schema()
    if not schema:
        return sql

    # Strip existing double quotes from identifiers first to avoid double-quoting
    sql = re.sub(r'"([a-zA-Z_][a-zA-Z0-9_]*)"', r'\1', sql)

    all_cols = set()
    for cols in schema.values():
        all_cols.update(cols)
    col_lookup = {c.lower(): c for c in all_cols}

    def _replace(m):
        word = m.group(0)

        if "." in word:
            parts = word.split(".", 1)
            if len(parts) == 2:
                tbl_part, col_part = parts
                key = col_part.lower()
                if key in col_lookup:
                    return f'{tbl_part}."{col_lookup[key]}"'
                return word

        if word.upper() in _SQL_KEYWORDS:
            return word

        key = word.lower()
        if key in col_lookup:
            return f'"{col_lookup[key]}"'
        return word

    return re.sub(
        r"\b[a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)?\b",
        _replace,
        sql,
    )
