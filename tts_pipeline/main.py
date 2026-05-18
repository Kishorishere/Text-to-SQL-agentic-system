import sys
import os
import csv
import json
import time
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tts_pipeline.executor import run_query

BENCHMARK_CSV = os.path.join(os.path.dirname(__file__), "..", "benchmark_questions.csv")
RESULTS_FILE = os.path.join(os.path.dirname(__file__), "..", "task3_results.json")


def load_questions():
    path = os.path.join(os.path.dirname(__file__), "..", "Week3_Task1_SQL_Benchmark.docx")
    if os.path.exists(BENCHMARK_CSV):
        with open(BENCHMARK_CSV, newline="", encoding="utf-8") as f:
            return [row["question"] for row in csv.DictReader(f)]
    questions = get_questions_from_memory()
    return questions


def get_questions_from_memory():
    return [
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


def main():
    questions = load_questions()
    results = []
    total = len(questions)
    success = 0
    failed = 0

    print("=" * 60)
    print(f" Task 3: Text-to-SQL Pipeline")
    print(f" Running {total} benchmark questions")
    print("=" * 60)
    print()

    for i, q in enumerate(questions, 1):
        print(f"  [{i:02d}/{total}] {q}")
        entry = run_query(q, max_retries=1)
        status = entry.get("status", "unknown")
        sql = entry.get("sql", "N/A")
        rows = entry.get("rows_count", 0)
        ms = entry.get("timing_ms", 0)
        method = "?"
        steps = entry.get("steps", [])
        if steps:
            method = steps[0].get("method", "?")

        if status == "success":
            print(f"         [OK]  {rows} rows  |  {method}  |  {ms}ms")
            print(f"         SQL:  {sql[:80]}...")
            success += 1
        else:
            print(f"         [FAIL]  {entry.get('error', 'unknown')}")
            failed += 1
        print()

        results.append({
            "question": q,
            "status": status,
            "sql": sql,
            "rows": rows,
            "timing_ms": ms,
            "method": method,
            "retries": entry.get("retries", 0),
        })

    # Summary
    print("=" * 60)
    print(f" Results: {success}/{total} success  |  {failed} failed")
    print(f" Logs: logs/")
    print("=" * 60)

    with open(RESULTS_FILE, "w") as f:
        json.dump(results, f, indent=2)
    print(f" Results saved to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
