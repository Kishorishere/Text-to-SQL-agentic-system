# Week 3 — Text-to-SQL Agent System

A multi-task project building an AI-powered Text-to-SQL pipeline, from benchmark preparation through to a production-style FastAPI agent.

---

## Quick Links

| Task | Code | Output / Results |
|---|---|---|
| **Task 1** | [`sql_agent.py`](sql_agent.py) | [`Week3_Task1_SQL_Benchmark_RESULTS.docx`](Week3_Task1_SQL_Benchmark_RESULTS.docx) · [`screenshots/`](screenshots/) |
| **Task 2** | [`task2_decomposition.py`](task2_decomposition.py) | [`Week3_Task2_Decomposition.docx`](Week3_Task2_Decomposition.docx) |
| **Task 3** | [`tts_pipeline/`](tts_pipeline/) | [`task3_results.json`](task3_results.json) · [`logs/`](logs/) |
| **Task 4** | [`fastapi_agent/`](fastapi_agent/) | `POST /agent/sql` → live server |

---

## Project Structure

```
week3/
├── .gitignore
├── README.md
├── requirements.txt
├── .env                              # DB credentials + Groq API key
│
├── sql_agent.py                      # Task 1
├── Week3_Task1_SQL_Benchmark_RESULTS.docx
│
├── task2_decomposition.py            # Task 2
├── Week3_Task2_Decomposition.docx
│
├── tts_pipeline/                     # Task 3
│   ├── config.py
│   ├── database.py
│   ├── sql_utils.py
│   ├── decomposer.py
│   ├── validator.py
│   ├── executor.py
│   └── main.py
│
├── fastapi_agent/                    # Task 4
│   ├── app.py
│   ├── agent.py
│   └── run.py
│
├── logs/                             # Execution logs
├── screenshots/                      # Task 1 result images
└── task3_results.json                # Task 3 benchmark results
```

---

## Task 1 — SQL Benchmark & Screenshot Agent

**Objective**: Prepare a benchmark dataset of 50 natural-language → SQL pairs with result screenshots.

| File | Description |
|---|---|
| [`sql_agent.py`](sql_agent.py) | Reads SQL queries from a Word docx, executes against PostgreSQL, renders results as images, and inserts them back into the docx |
| [`Week3_Task1_SQL_Benchmark_RESULTS.docx`](Week3_Task1_SQL_Benchmark_RESULTS.docx) | Final output document with all 50 query results as embedded screenshots, plain formatting |
| [`screenshots/`](screenshots/) | 50 individual PNG screenshots (one per query) |

**How to run:**
```bash
python sql_agent.py
```

**Key features:**
- Auto-quotes camelCase column names (PostgreSQL case-folding fix)
- Renders result tables as clean PNG images
- Handles encoding for Windows terminals (ASCII-safe output)

---

## Task 2 — Query Understanding (Decomposition)

**Objective**: Break each natural language question into structured components before writing SQL.

| File | Description |
|---|---|
| [`task2_decomposition.py`](task2_decomposition.py) | Generates the structured decomposition document |
| [`Week3_Task2_Decomposition.docx`](Week3_Task2_Decomposition.docx) | Output: 50 questions with Intent, Tables, Columns, Filters, Joins, and SQL |

**How to run:**
```bash
python task2_decomposition.py
```

**Decomposition format per question:**
```
Q01: List all products
├── Intent:     Retrieve all products
├── Tables:     products
├── Columns:    *
├── Filters:    None
├── Joins:      None
└── SQL:        SELECT * FROM products;
```

---

## Task 3 — Text-to-SQL Pipeline (CLI)

**Objective**: Build a pipeline that converts natural language questions into executable SQL using Groq API with rule-based fallback.

| File | Description |
|---|---|
| [`tts_pipeline/config.py`](tts_pipeline/config.py) | Environment configuration |
| [`tts_pipeline/database.py`](tts_pipeline/database.py) | PostgreSQL connection + schema introspection |
| [`tts_pipeline/sql_utils.py`](tts_pipeline/sql_utils.py) | Identifier auto-quoting (handles camelCase columns) |
| [`tts_pipeline/decomposer.py`](tts_pipeline/decomposer.py) | Decomposition + SQL generation via Groq API; fallback to 50 pre-mapped queries |
| [`tts_pipeline/validator.py`](tts_pipeline/validator.py) | Safety validation (SELECT-only, no DML) |
| [`tts_pipeline/executor.py`](tts_pipeline/executor.py) | Execute with 1 retry attempt + JSON logging |
| [`tts_pipeline/main.py`](tts_pipeline/main.py) | CLI benchmark launcher |
| [`task3_results.json`](task3_results.json) | Full benchmark results (50/50 success) |
| [`logs/`](logs/) | Per-query execution logs (JSON) |

**How to run:**
```bash
python -m tts_pipeline.main
```

**Results:** 50/50 queries pass (100% success rate).

**Flow:**
```
Question → Rule Fallback? → Yes → Execute (instant)
                            → No  → Groq Decompose → Groq SQL Gen → Quote → Execute
                                                                     ↓ Error
                                                              Retry (1x) → Groq Fix → Execute
```

---

## Task 4 — Mini SQL Agent (FastAPI)

**Objective**: A production-style agentic endpoint that decomposes questions, generates SQL, executes with retry, and returns natural-language summaries.

| File | Description |
|---|---|
| [`fastapi_agent/app.py`](fastapi_agent/app.py) | FastAPI application with `POST /agent/sql` |
| [`fastapi_agent/agent.py`](fastapi_agent/agent.py) | Agent orchestrator (decompose → SQL → execute → retry 3x → summarize) |
| [`fastapi_agent/run.py`](fastapi_agent/run.py) | Server launcher |

**How to start:**
```bash
python fastapi_agent/run.py
# Server starts at http://localhost:8000
```

**Example request:**
```bash
curl -X POST http://localhost:8000/agent/sql \
  -H "Content-Type: application/json" \
  -d '{"question": "How many customers are from the USA?"}'
```

**Example response:**
```json
{
  "question": "How many customers are from the USA?",
  "sql": "SELECT COUNT(\"customerNumber\") FROM customers WHERE \"country\" = 'USA';",
  "result": {
    "columns": ["count"],
    "rows": [[36]],
    "count": 1
  },
  "summary": "There are 36 customers from the USA.",
  "status": "success",
  "timing_ms": 1522,
  "retries": 0
}
```

**Agent flow:**
```
POST /agent/sql {question}
  → Step 1: Rule fallback or Groq decomposition
  → Step 2: SQL generation (+ identifier auto-quoting)
  → Step 3: Validate (SELECT-only safety check)
  → Step 4: Execute (up to 3 retries on error)
  → Step 5: Natural language summary via Groq
  → Return {sql, result, summary, status, timing, retries}
```

---

## Database Schema

The system connects to PostgreSQL (`classicmodels` sample DB) with these tables:

| Table | Key Columns |
|---|---|
| `customers` | `customerNumber`, `customerName`, `city`, `country`, `salesRepEmployeeNumber` |
| `employees` | `employeeNumber`, `lastName`, `firstName`, `officeCode`, `reportsTo`, `jobTitle` |
| `offices` | `officeCode`, `city`, `country` |
| `orders` | `orderNumber`, `orderDate`, `status`, `customerNumber` |
| `orderdetails` | `orderNumber`, `productCode`, `quantityOrdered`, `priceEach` |
| `payments` | `customerNumber`, `checkNumber`, `amount`, `paymentDate` |
| `products` | `productCode`, `productName`, `productLine`, `productVendor`, `quantityInStock`, `buyPrice`, `MSRP` |
| `productlines` | `productLine`, `textDescription` |

> **Note:** Columns use camelCase (e.g., `"customerName"`, `"buyPrice"`). The system auto-quotes all identifiers.

---

## Configuration

Copy `.env` and set:

```env
GROQ_API_KEY=gsk_...              # Groq API key for LLM calls
POSTGRES_HOST=localhost
POSTGRES_PORT=5433
POSTGRES_DB=classicmodels
POSTGRES_USER=admin
POSTGRES_PASSWORD=k
```

---

## Requirements

```bash
pip install -r requirements.txt
```

Key dependencies: `psycopg2-binary`, `groq`, `fastapi`, `uvicorn`, `python-docx`, `matplotlib`, `pandas`, `python-dotenv`
