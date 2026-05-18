import time
import json
import os
from datetime import datetime
from .database import execute_sql, fetch_schema
from .validator import validate_sql
from .decomposer import get_sql, generate_sql_with_groq, decompose_with_groq

LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")


def _log_entry(entry: dict):
    os.makedirs(LOG_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(LOG_DIR, f"query_{ts}.json")
    with open(path, "w") as f:
        json.dump(entry, f, indent=2, default=str)


def run_query(question: str, max_retries: int = 1):
    entry = {
        "question": question,
        "timestamp": datetime.now().isoformat(),
        "retries": 0,
        "steps": [],
    }
    t0 = time.time()

    step = {"name": "sql_generation", "method": "", "sql": ""}
    sql, method = get_sql(question)
    step["method"] = method
    step["sql"] = sql or ""
    entry["steps"].append(step)

    if not sql:
        entry["status"] = "failed"
        entry["error"] = "Could not generate SQL"
        entry["timing_ms"] = int((time.time() - t0) * 1000)
        _log_entry(entry)
        return entry

    t1 = time.time()
    entry["timing_sql_gen_ms"] = int((t1 - t0) * 1000)

    for attempt in range(max_retries + 1):
        is_valid, msg = validate_sql(sql)
        if not is_valid:
            entry["status"] = "validation_failed"
            entry["error"] = msg
            entry["timing_ms"] = int((time.time() - t0) * 1000)
            _log_entry(entry)
            return entry

        try:
            cols, rows = execute_sql(sql)
            entry["columns"] = cols
            entry["rows_count"] = len(rows)
            entry["result"] = rows[:50]
            entry["status"] = "success"
            entry["sql"] = sql
            entry["retries"] = attempt
            entry["timing_ms"] = int((time.time() - t0) * 1000)
            _log_entry(entry)
            return entry

        except Exception as e:
            err = str(e)
            entry["error"] = err
            entry["retries"] = attempt

            if attempt < max_retries:
                decomp = decompose_with_groq(question)
                if decomp and "error" not in decomp:
                    decomp["error_hint"] = err
                    fixed = generate_sql_with_groq(question, decomp)
                    if fixed:
                        sql = fixed
                        entry["steps"].append({
                            "name": f"retry_{attempt + 1}",
                            "sql": sql,
                        })
                        continue

            entry["status"] = "failed"
            entry["sql"] = sql
            entry["timing_ms"] = int((time.time() - t0) * 1000)
            _log_entry(entry)
            return entry

    entry["status"] = "failed"
    entry["timing_ms"] = int((time.time() - t0) * 1000)
    _log_entry(entry)
    return entry
