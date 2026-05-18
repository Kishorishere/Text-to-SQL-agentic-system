import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
import json
from datetime import datetime
from groq import Groq

from tts_pipeline.config import GROQ_API_KEY, GROQ_MODEL
from tts_pipeline.decomposer import decompose_with_groq, generate_sql_with_groq, _keyword_fallback, _schema_summary
from tts_pipeline.database import execute_sql, fetch_schema
from tts_pipeline.validator import validate_sql
from tts_pipeline.sql_utils import quote_sql

SUMMARY_PROMPT = """You are a helpful assistant. Summarize the SQL query result in natural language.

Question: {question}
SQL: {sql}
Result: {result}

Return a concise one-sentence natural language answer."""


def _summarize(question, sql, result):
    try:
        client = Groq(api_key=GROQ_API_KEY)
        prompt = SUMMARY_PROMPT.format(question=question, sql=sql, result=json.dumps(result[:5]))
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        return f"The query returned {len(result)} row(s)."


def agent_process(question: str):
    t0 = time.time()
    steps_log = []
    sql = None
    result = []
    status = "success"
    error = None
    retries = 0
    method = "rule"

    # Step 1: Get SQL
    t1 = time.time()
    known_result = _keyword_fallback(question)
    if known_result:
        sql = known_result
        method = "rule"
        steps_log.append({"step": "sql_generation", "method": "rule"})
    else:
        decomp = decompose_with_groq(question)
        steps_log.append({"step": "decomposition", "result": decomp})
        if decomp and "error" not in decomp:
            sql = generate_sql_with_groq(question, decomp)
            if sql:
                sql = quote_sql(sql)
            method = "groq"
        steps_log.append({"step": "sql_generation", "method": method, "sql": sql})

    if not sql:
        status = "failed"
        error = "Could not generate SQL"
        return _build_response(question, sql, result, status, error, t0, retries, steps_log)

    # Validate
    valid, msg = validate_sql(sql)
    if not valid:
        status = "failed"
        error = msg
        return _build_response(question, sql, result, status, error, t0, retries, steps_log)

    # Execute with retries (max 3)
    for attempt in range(4):
        try:
            cols, rows = execute_sql(sql)
            result = {"columns": cols, "rows": rows[:100], "count": len(rows)}
            status = "success"
            retries = attempt
            steps_log.append({"step": "execute", "attempt": attempt, "status": "success"})

            # Generate summary
            summary = _summarize(question, sql, rows)
            steps_log.append({"step": "summarize"})

            return _build_response(question, sql, result, status, error, t0, retries, steps_log, summary)

        except Exception as e:
            error = str(e)
            steps_log.append({"step": "execute", "attempt": attempt, "status": "error", "error": error})
            if attempt < 3:
                decomp = decompose_with_groq(question)
                if decomp and "error" not in decomp:
                    decomp["error_hint"] = error
                    new_sql = generate_sql_with_groq(question, decomp)
                    if new_sql:
                        sql = quote_sql(new_sql)
                        steps_log.append({"step": "retry_sql", "sql": sql})
                        continue
            break

    status = "failed"
    return _build_response(question, sql, result, status, error, t0, retries, steps_log)


def _build_response(question, sql, result, status, error, t0, retries, steps_log, summary=None):
    timing = int((time.time() - t0) * 1000)
    resp = {
        "question": question,
        "sql": sql or "",
        "result": result,
        "summary": summary or f"Query {status}. {error or ''}",
        "status": status,
        "timing_ms": timing,
        "retries": retries,
    }
    if error:
        resp["error"] = error
    resp["_debug"] = {"steps": steps_log}
    return resp
