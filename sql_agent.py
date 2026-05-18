"""
SQL Screenshot Agent
Reads SQL from Word doc → executes against Postgres → renders result as image → inserts back into doc
"""

import os
import io
import re
import sys
import psycopg2
import psycopg2.extras
import pandas as pd

# ── Replace emoji with ASCII for Windows cp1252 terminals ──────────────────
_OK   = "[OK]"
_FAIL = "[FAIL]"
_WARN = "[WARN]"
if sys.platform != "win32" or (hasattr(sys.stdout, "encoding") and sys.stdout.encoding.lower() in ("utf-8", "utf8")):
    _OK   = "\u2705"
    _FAIL = "\u274c"
    _WARN = "\u26a0\ufe0f"
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib import font_manager
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Emu
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from copy import deepcopy
import traceback
import shutil
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
INPUT_DOCX  = "Week3_Task1_SQL_Benchmark.docx"
OUTPUT_DOCX = "Week3_Task1_SQL_Benchmark_RESULTS.docx"
SCREENSHOTS_DIR = "screenshots"

DB_CONFIG = {
    "host":     os.getenv("POSTGRES_HOST",     "localhost"),
    "port":     int(os.getenv("POSTGRES_PORT", "5433")),
    "dbname":   os.getenv("POSTGRES_DB",       "classicmodels"),
    "user":     os.getenv("POSTGRES_USER",     "admin"),
    "password": os.getenv("POSTGRES_PASSWORD", "k"),
}

MAX_ROWS_DISPLAY = 50   # cap rows shown in screenshot
IMG_WIDTH_INCHES = 6.5  # image width inserted into doc


# ── SQL identifier quoting ──────────────────────────────────────────────────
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


def _build_schema_map():
    """Query information_schema and return {table: [column_names]}."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
        """)
        schema = {}
        for t, c in cur.fetchall():
            schema.setdefault(t, []).append(c)
        return schema
    finally:
        conn.close()


def _quote_sql_identifiers(sql: str, schema_map: dict) -> str:
    """Wrap identifiers matching DB column names in double quotes."""
    if not schema_map:
        return sql

    all_cols = set()
    for cols in schema_map.values():
        all_cols.update(cols)
    col_lookup = {c.lower(): c for c in all_cols}

    def _replace(m):
        word = m.group(0)

        # Handle table.column pattern
        if '.' in word:
            parts = word.split('.', 1)
            if len(parts) == 2:
                tbl_part, col_part = parts
                key = col_part.lower()
                if key in col_lookup:
                    return f'{tbl_part}."{col_lookup[key]}"'
                return word

        # Skip SQL keywords and function names
        if word.upper() in _SQL_KEYWORDS:
            return word

        key = word.lower()
        if key in col_lookup:
            return f'"{col_lookup[key]}"'
        return word

    return re.sub(
        r'\b[a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)?\b',
        _replace,
        sql,
    )


# ── DB helpers ────────────────────────────────────────────────────────────────
def get_connection():
    return psycopg2.connect(**DB_CONFIG)


_SCHEMA_MAP = None


def run_query(sql: str):
    """Return (columns, rows) or raise on error."""
    global _SCHEMA_MAP
    if _SCHEMA_MAP is None:
        _SCHEMA_MAP = _build_schema_map()

    quoted_sql = _quote_sql_identifiers(sql, _SCHEMA_MAP)
    conn = get_connection()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cur.execute(quoted_sql)
        cols = [d[0] for d in cur.description]
        rows = [list(r) for r in cur.fetchall()]
        return cols, rows
    finally:
        conn.close()


# ── Image rendering ───────────────────────────────────────────────────────────
HEADER_COLOR = "#2C3E50"
ALT_ROW_COLOR = "#F2F4F7"
WHITE = "#FFFFFF"
TEXT_COLOR = "#1A1A2E"
BORDER_COLOR = "#BDC3C7"
FONT_SIZE = 9
HEADER_FONT_SIZE = 9.5


def render_table_image(cols, rows, title: str, img_path: str, total_rows: int):
    """Render a pandas-style table as a clean PNG."""
    truncated = len(rows) < total_rows
    display_rows = rows[:MAX_ROWS_DISPLAY]

    n_rows = len(display_rows)
    n_cols = len(cols)

    # Dynamic figure sizing
    row_height = 0.28
    header_height = 0.4
    fig_height = max(1.5, header_height + n_rows * row_height + 0.6)
    fig_width = max(5, min(14, n_cols * 1.4 + 0.5))

    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    ax.axis("off")
    fig.patch.set_facecolor(WHITE)

    if n_rows == 0:
        ax.text(0.5, 0.5, "Query returned 0 rows.",
                ha="center", va="center", fontsize=11,
                color="#888", transform=ax.transAxes)
        fig.suptitle(title, fontsize=11, fontweight="bold",
                     color=TEXT_COLOR, y=0.97, x=0.05, ha="left")
        plt.tight_layout()
        plt.savefig(img_path, dpi=150, bbox_inches="tight",
                    facecolor=WHITE, edgecolor="none")
        plt.close(fig)
        return

    # Format cell values
    str_rows = []
    for row in display_rows:
        str_rows.append([
            "" if v is None else (str(v)[:40] + "…" if len(str(v)) > 40 else str(v))
            for v in row
        ])

    tbl = ax.table(
        cellText=str_rows,
        colLabels=cols,
        loc="center",
        cellLoc="left",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(FONT_SIZE)
    tbl.auto_set_column_width(list(range(n_cols)))

    # Style header
    for c in range(n_cols):
        cell = tbl[0, c]
        cell.set_facecolor(HEADER_COLOR)
        cell.get_text().set_color("white")
        cell.get_text().set_fontweight("bold")
        cell.get_text().set_fontsize(HEADER_FONT_SIZE)
        cell.set_edgecolor(BORDER_COLOR)
        cell.set_height(header_height / fig_height)

    # Style data rows
    for r in range(1, n_rows + 1):
        bg = ALT_ROW_COLOR if r % 2 == 0 else WHITE
        for c in range(n_cols):
            cell = tbl[r, c]
            cell.set_facecolor(bg)
            cell.get_text().set_color(TEXT_COLOR)
            cell.get_text().set_fontsize(FONT_SIZE)
            cell.set_edgecolor(BORDER_COLOR)
            cell.set_height(row_height / fig_height)

    # Title & footer
    subtitle = f"{total_rows} row{'s' if total_rows != 1 else ''} returned"
    if truncated:
        subtitle += f"  (showing first {MAX_ROWS_DISPLAY})"
    fig.text(0.02, 0.98, title, fontsize=10, fontweight="bold",
             color=TEXT_COLOR, va="top")
    fig.text(0.02, 0.01, subtitle, fontsize=7.5,
             color="#666", va="bottom", style="italic")

    plt.tight_layout(pad=0.4)
    plt.savefig(img_path, dpi=150, bbox_inches="tight",
                facecolor=WHITE, edgecolor="none")
    plt.close(fig)


def render_error_image(q_num: str, sql: str, error: str, img_path: str):
    """Render an error card."""
    fig, ax = plt.subplots(figsize=(8, 2.5))
    ax.axis("off")
    fig.patch.set_facecolor("#FFF3F3")
    ax.text(0.5, 0.75, f"[ERROR] {q_num} — Query Error",
            ha="center", va="center", fontsize=12, fontweight="bold",
            color="#C0392B", transform=ax.transAxes)
    ax.text(0.5, 0.35, error[:200],
            ha="center", va="center", fontsize=8.5,
            color="#7F1E1E", transform=ax.transAxes, wrap=True)
    plt.tight_layout()
    plt.savefig(img_path, dpi=120, bbox_inches="tight",
                facecolor="#FFF3F3", edgecolor="none")
    plt.close(fig)


# ── DOCX helpers ──────────────────────────────────────────────────────────────
def clear_table_cell(table):
    """Remove all content from the single-cell result placeholder table."""
    cell = table.rows[0].cells[0]
    # Clear existing paragraphs
    for p in cell.paragraphs[1:]:
        p._element.getparent().remove(p._element)
    cell.paragraphs[0].clear()
    return cell


def insert_image_into_cell(cell, img_path: str):
    """Insert an image as the only content in a table cell."""
    p = cell.paragraphs[0]
    run = p.add_run()
    run.add_picture(img_path, width=Inches(IMG_WIDTH_INCHES))


def get_table_element_index(doc, table):
    """Return the index of a table's XML element in the document body."""
    body = doc.element.body
    for i, child in enumerate(body):
        if child is table._tbl:
            return i
    return -1


# ── Doc parsing ───────────────────────────────────────────────────────────────
def parse_questions(doc):
    questions = []
    i = 1  # skip tier-header table at index 0
    while i < len(doc.tables) - 2:
        tbl = doc.tables[i]
        row0 = tbl.rows[0]
        cell0 = row0.cells[0].text.strip()

        if len(row0.cells) >= 2 and cell0.startswith("Q") and cell0[1:3].isdigit():
            q_num   = cell0
            q_title = row0.cells[1].text.strip()

            sql_tbl = doc.tables[i + 2]
            sql     = "\n".join(
                cell.text for row in sql_tbl.rows for cell in row.cells
            ).strip()

            # Result table: i+3, but only if it's a placeholder (not next Q)
            res_tbl_idx = None
            if i + 3 < len(doc.tables):
                cand = doc.tables[i + 3]
                cand_text = cand.rows[0].cells[0].text.strip()
                if not (cand_text.startswith("Q") and cand_text[1:3].isdigit()):
                    res_tbl_idx = i + 3

            questions.append({
                "num": q_num,
                "title": q_title,
                "sql": sql,
                "res_table_idx": res_tbl_idx,
            })
            i += 1
        else:
            i += 1

    return questions


# ── Main agent ────────────────────────────────────────────────────────────────
def main():
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

    print("=" * 60)
    print(" SQL Screenshot Agent")
    print(f" DB: {DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}")
    print(f" Input:  {INPUT_DOCX}")
    print(f" Output: {OUTPUT_DOCX}")
    print("=" * 60)

    # Test DB connection
    try:
        conn = get_connection()
        conn.close()
        print(f"{_OK}  Database connection OK\n")
    except Exception as e:
        print(f"{_FAIL}  Cannot connect to database: {e}")
        sys.exit(1)

    # Copy original doc
    shutil.copy(INPUT_DOCX, OUTPUT_DOCX)
    doc = Document(OUTPUT_DOCX)

    questions = parse_questions(doc)
    print(f"[DOC] Parsed {len(questions)} questions from document\n")

    ok = 0
    skipped = 0
    errors = 0

    for q in questions:
        q_num  = q["num"]
        q_title = q["title"]
        sql    = q["sql"]
        res_idx = q["res_table_idx"]

        print(f"  [{q_num}] {q_title}")

        # Skip if no result placeholder
        if res_idx is None:
            print(f"         {_WARN}  No result placeholder table found - skipping\n")
            skipped += 1
            continue

        img_path = os.path.join(SCREENSHOTS_DIR, f"{q_num}.png")

        try:
            cols, rows = run_query(sql)
            total_rows = len(rows)
            render_table_image(cols, rows, f"{q_num}: {q_title}", img_path, total_rows)
            print(f"         {_OK}  {total_rows} row(s) -> screenshot saved")
            ok += 1
        except Exception as e:
            err_msg = str(e).split("\n")[0]
            print(f"         {_FAIL}  Error: {err_msg}")
            render_error_image(q_num, sql, err_msg, img_path)
            errors += 1

        # Insert image into result table
        try:
            res_table = doc.tables[res_idx]
            cell = clear_table_cell(res_table)
            insert_image_into_cell(cell, img_path)
        except Exception as e:
            print(f"         {_WARN}  Could not insert image: {e}")

        print()

    # Save
    doc.save(OUTPUT_DOCX)

    print("=" * 60)
    print(f"{_OK}  Done!  {ok} queries ran  |  {errors} errors  |  {skipped} skipped")
    print(f"     Output: {OUTPUT_DOCX}")
    print(f"     Screenshots: {SCREENSHOTS_DIR}/")
    print("=" * 60)


if __name__ == "__main__":
    main()
