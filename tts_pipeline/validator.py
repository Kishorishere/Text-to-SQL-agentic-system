import re

_DML_PATTERN = re.compile(r'\b(DELETE|DROP|UPDATE|INSERT|ALTER|CREATE|TRUNCATE|REPLACE)\b', re.IGNORECASE)


def validate_sql(sql: str):
    if not sql or not sql.strip():
        return False, "Empty SQL"
    if _DML_PATTERN.search(sql):
        return False, "Only SELECT queries are allowed"
    sql_upper = sql.strip().upper()
    if not sql_upper.startswith("SELECT"):
        return False, "Only SELECT queries are allowed"
    return True, "OK"
