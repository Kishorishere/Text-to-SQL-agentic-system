"""
Task 2: Query Understanding – Decomposition Docx Generator
Reads the 50 benchmark questions and generates a structured decomposition document.
"""

import os
import sys
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

sys.path.insert(0, os.path.dirname(__file__))

from tts_pipeline.decomposer import _KNOWN_SQL

QUESTIONS = [
    "List all products",
    "Get all customers",
    "Show all orders",
    "List all employees",
    "Get all offices",
    "Show all product lines",
    "List all payments",
    "Get product names and prices",
    "Get customer names and cities",
    "List employee first and last names",
    "Get all order dates",
    "Show product vendor list",
    "Get all product codes",
    "List all countries from offices",
    "Show all order statuses",
    "Get all payment amounts",
    "List all job titles",
    "Get customer phone numbers",
    "Show product MSRP values",
    "List order numbers",
    "Get orders with customer names",
    "Get employees with office city",
    "Get payments with customer names",
    "Get order details with product names",
    "Get products with product line description",
    "Get customers with sales rep names",
    "Get orders with customer city",
    "Get employees and their manager",
    "Get orderdetails with product vendor",
    "Get payments with customer country",
    "Count customers per country",
    "Total payments per customer",
    "Number of orders per status",
    "Products per product line",
    "Employees per office",
    "Total stock per product vendor",
    "Average buy price per product line",
    "Orders per customer",
    "Max MSRP per product line",
    "Min buy price per vendor",
    "Total number of customers",
    "Total number of products",
    "Total revenue from payments",
    "Average product price",
    "Max payment amount",
    "Min payment amount",
    "Count total orders",
    "Total quantity in stock",
    "Average MSRP",
    "Number of employees",
]


def _intent(q: str):
    if q.lower().startswith("list") or q.lower().startswith("get") or q.lower().startswith("show"):
        return f"Retrieve all {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("count"):
        return f"Count the number of {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("total"):
        return f"Calculate total of {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("number of"):
        return f"Count number of {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("average"):
        return f"Calculate average of {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("max"):
        return f"Find maximum {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("min"):
        return f"Find minimum {q.split(' ', 1)[1].lower()}"
    if q.lower().startswith("products per") or q.lower().startswith("employees per"):
        return f"Count {q.split(' ', 1)[0].lower()} grouped by {q.split(' ', 1)[1].lower()}"
    return f"Query about {q.lower()}"


def _parse_decomposition(sql: str, question: str):
    sql_upper = sql.upper().strip()
    decomposition = {
        "intent": _intent(question),
        "tables": [],
        "columns": [],
        "filters": [],
        "joins": [],
    }

    # Extract tables from FROM clause
    from_idx = sql_upper.find("FROM")
    if from_idx >= 0:
        after_from = sql[from_idx + 4:].strip().rstrip(";")
        # Handle JOINs
        parts = after_from.split()
        for p in parts:
            p = p.strip().rstrip(";,")
            if p and p[0].isalpha() and not p[0].isupper():
                decomposition["tables"].append(p.lower())
                break

    # Check for JOINs
    if "JOIN" in sql_upper:
        join_parts = sql_upper.split("JOIN")
        for jp in join_parts[1:]:
            parts = jp.strip().split()
            if parts:
                decomposition["tables"].append(parts[0].lower())
            if "ON" in jp:
                on_part = jp.split("ON")[1].strip()
                decomposition["joins"].append(on_part.rstrip(";").strip())

    # Deduplicate tables
    decomposition["tables"] = list(dict.fromkeys(decomposition["tables"]))

    # Extract columns from SELECT
    select_end = sql_upper.find("FROM")
    if select_end >= 0:
        select_clause = sql[6:select_end].strip()
        cols = [c.strip() for c in select_clause.split(",")]
        decomposition["columns"] = cols

    # Extract filters from WHERE
    if "WHERE" in sql_upper:
        where_part = sql_upper.split("WHERE")[1].strip()
        if "GROUP" in where_part:
            where_part = where_part.split("GROUP")[0]
        if "ORDER" in where_part:
            where_part = where_part.split("ORDER")[0]
        if "HAVING" in where_part:
            where_part = where_part.split("HAVING")[0]
        filters = [f.strip() for f in where_part.split("AND")]
        decomposition["filters"] = filters

    return decomposition


def main():
    doc = Document()

    # Title
    title = doc.add_heading("Task 2: Query Understanding", level=0)
    subtitle = doc.add_paragraph(
        "Structured Decomposition of 50 Benchmark Questions\n"
        "Each question is broken into Intent, Tables, Columns, Filters, Joins, and SQL."
    )
    subtitle.style = doc.styles["Normal"]

    for i, q in enumerate(QUESTIONS, 1):
        sql = _KNOWN_SQL.get(q.lower().strip(), "N/A")
        dec = _parse_decomposition(sql, q)

        # Question heading
        doc.add_heading(f"Q{i:02d}: {q}", level=2)

        # Decomposition table
        table = doc.add_table(rows=6, cols=2, style="Light Grid Accent 1")
        table.columns[0].width = Inches(1.2)
        table.columns[1].width = Inches(5.3)

        data = [
            ("Intent", dec["intent"]),
            ("Tables", ", ".join(dec["tables"]) if dec["tables"] else "None"),
            ("Columns", ", ".join(dec["columns"]) if dec["columns"] else "*"),
            ("Filters", ", ".join(dec["filters"]) if dec["filters"] else "None"),
            ("Joins", "; ".join(dec["joins"]) if dec["joins"] else "None"),
            ("SQL", sql),
        ]

        for row_idx, (label, value) in enumerate(data):
            cell0 = table.rows[row_idx].cells[0]
            cell1 = table.rows[row_idx].cells[1]
            cell0.text = label
            cell1.text = value
            for p in cell0.paragraphs:
                for run in p.runs:
                    run.bold = True
            for p in cell1.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)

        doc.add_paragraph()  # spacer

    # Save
    output_path = os.path.join(os.path.dirname(__file__), "Week3_Task2_Decomposition.docx")
    doc.save(output_path)
    print(f"Decomposition document saved to: {output_path}")


if __name__ == "__main__":
    main()
