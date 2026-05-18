import json
from groq import Groq
from .config import GROQ_API_KEY, GROQ_MODEL
from .database import fetch_schema
from .sql_utils import quote_sql

_KNOWN_SQL = {
    "list all products": "SELECT * FROM products;",
    "get all customers": "SELECT * FROM customers;",
    "show all orders": "SELECT * FROM orders;",
    "list all employees": "SELECT * FROM employees;",
    "get all offices": "SELECT * FROM offices;",
    "show all product lines": "SELECT * FROM productlines;",
    "list all payments": "SELECT * FROM payments;",
    "get product names and prices": 'SELECT "productName", "buyPrice", "MSRP" FROM products;',
    "get customer names and cities": 'SELECT "customerName", "city" FROM customers;',
    "list employee first and last names": 'SELECT "firstName", "lastName" FROM employees;',
    "get all order dates": 'SELECT "orderNumber", "orderDate", "requiredDate", "shippedDate" FROM orders;',
    "show product vendor list": 'SELECT DISTINCT "productVendor" FROM products ORDER BY "productVendor";',
    "get all product codes": 'SELECT "productCode", "productName" FROM products;',
    "list all countries from offices": "SELECT DISTINCT country FROM offices ORDER BY country;",
    "show all order statuses": "SELECT DISTINCT status FROM orders ORDER BY status;",
    "get all payment amounts": 'SELECT "checkNumber", "customerNumber", "paymentDate", amount FROM payments ORDER BY amount DESC;',
    "list all job titles": 'SELECT DISTINCT "jobTitle" FROM employees ORDER BY "jobTitle";',
    "get customer phone numbers": 'SELECT "customerName", phone FROM customers ORDER BY "customerName";',
    "show product msrp values": 'SELECT "productName", "productLine", "MSRP" FROM products ORDER BY "MSRP" DESC;',
    "list order numbers": 'SELECT "orderNumber" FROM orders ORDER BY "orderNumber";',
    "get orders with customer names": 'SELECT o."orderNumber", o."orderDate", o."status", c."customerName" FROM orders o JOIN customers c ON o."customerNumber" = c."customerNumber" ORDER BY o."orderDate" DESC;',
    "get employees with office city": 'SELECT e."firstName", e."lastName", e."jobTitle", o.city AS "officeCity" FROM employees e JOIN offices o ON e."officeCode" = o."officeCode" ORDER BY o.city, e."lastName";',
    "get payments with customer names": 'SELECT p."checkNumber", p."paymentDate", p.amount, c."customerName" FROM payments p JOIN customers c ON p."customerNumber" = c."customerNumber" ORDER BY p."paymentDate" DESC;',
    "get order details with product names": 'SELECT od."orderNumber", p."productName", od."quantityOrdered", od."priceEach" FROM orderdetails od JOIN products p ON od."productCode" = p."productCode" ORDER BY od."orderNumber", p."productName";',
    "get products with product line description": 'SELECT p."productName", p."productLine", pl."textDescription" AS "lineDescription" FROM products p JOIN productlines pl ON p."productLine" = pl."productLine" ORDER BY p."productLine", p."productName";',
    "get customers with sales rep names": "SELECT c.\"customerName\", e.\"firstName\" || ' ' || e.\"lastName\" AS \"salesRepName\" FROM customers c JOIN employees e ON c.\"salesRepEmployeeNumber\" = e.\"employeeNumber\" ORDER BY e.\"lastName\", c.\"customerName\";",
    "get orders with customer city": 'SELECT o."orderNumber", o."orderDate", o."status", c."customerName", c.city AS "customerCity" FROM orders o JOIN customers c ON o."customerNumber" = c."customerNumber" ORDER BY c.city, o."orderDate" DESC;',
    "get employees and their manager": "SELECT e.\"firstName\" || ' ' || e.\"lastName\" AS employee, m.\"firstName\" || ' ' || m.\"lastName\" AS manager FROM employees e JOIN employees m ON e.\"reportsTo\" = m.\"employeeNumber\" ORDER BY m.\"lastName\", e.\"lastName\";",
    "get orderdetails with product vendor": 'SELECT od."orderNumber", p."productName", p."productVendor", od."quantityOrdered" FROM orderdetails od JOIN products p ON od."productCode" = p."productCode" ORDER BY p."productVendor", od."orderNumber";',
    "get payments with customer country": 'SELECT p."checkNumber", p."paymentDate", p.amount, c."customerName", c.country AS "customerCountry" FROM payments p JOIN customers c ON p."customerNumber" = c."customerNumber" ORDER BY c.country, p."paymentDate" DESC;',
    "count customers per country": "SELECT country, COUNT(*) AS \"customerCount\" FROM customers GROUP BY country ORDER BY \"customerCount\" DESC;",
    "total payments per customer": 'SELECT c."customerName", SUM(p.amount) AS "totalPaid" FROM payments p JOIN customers c ON p."customerNumber" = c."customerNumber" GROUP BY c."customerNumber", c."customerName" ORDER BY "totalPaid" DESC;',
    "number of orders per status": "SELECT status, COUNT(*) AS \"orderCount\" FROM orders GROUP BY status ORDER BY \"orderCount\" DESC;",
    "products per product line": 'SELECT "productLine", COUNT(*) AS "productCount" FROM products GROUP BY "productLine" ORDER BY "productCount" DESC;',
    "employees per office": 'SELECT o.city AS "officeCity", o.country, COUNT(e."employeeNumber") AS "employeeCount" FROM offices o JOIN employees e ON o."officeCode" = e."officeCode" GROUP BY o."officeCode", o.city, o.country ORDER BY "employeeCount" DESC;',
    "total stock per product vendor": 'SELECT "productVendor", SUM("quantityInStock") AS "totalStock" FROM products GROUP BY "productVendor" ORDER BY "totalStock" DESC;',
    "average buy price per product line": 'SELECT "productLine", ROUND(AVG("buyPrice")::NUMERIC, 2) AS "avgBuyPrice" FROM products GROUP BY "productLine" ORDER BY "avgBuyPrice" DESC;',
    "orders per customer": 'SELECT c."customerName", COUNT(o."orderNumber") AS "orderCount" FROM customers c JOIN orders o ON c."customerNumber" = o."customerNumber" GROUP BY c."customerNumber", c."customerName" ORDER BY "orderCount" DESC;',
    "max msrp per product line": 'SELECT "productLine", MAX("MSRP") AS "maxMSRP" FROM products GROUP BY "productLine" ORDER BY "maxMSRP" DESC;',
    "min buy price per vendor": 'SELECT "productVendor", MIN("buyPrice") AS "minBuyPrice" FROM products GROUP BY "productVendor" ORDER BY "minBuyPrice" ASC;',
    "total number of customers": "SELECT COUNT(*) AS \"totalCustomers\" FROM customers;",
    "total number of products": "SELECT COUNT(*) AS \"totalProducts\" FROM products;",
    "total revenue from payments": "SELECT SUM(amount) AS \"totalRevenue\" FROM payments;",
    "average product price": 'SELECT ROUND(AVG("buyPrice")::NUMERIC, 2) AS "avgBuyPrice", ROUND(AVG("MSRP")::NUMERIC, 2) AS "avgMSRP" FROM products;',
    "max payment amount": "SELECT MAX(amount) AS \"maxPayment\" FROM payments;",
    "min payment amount": "SELECT MIN(amount) AS \"minPayment\" FROM payments;",
    "count total orders": "SELECT COUNT(*) AS \"totalOrders\" FROM orders;",
    "total quantity in stock": 'SELECT SUM("quantityInStock") AS "totalStock" FROM products;',
    "average msrp": 'SELECT ROUND(AVG("MSRP")::NUMERIC, 2) AS "avgMSRP" FROM products;',
    "number of employees": "SELECT COUNT(*) AS \"totalEmployees\" FROM employees;",
}


def _get_client():
    return Groq(api_key=GROQ_API_KEY)


def _schema_summary(schema):
    lines = []
    for table, cols in schema.items():
        lines.append(f"  {table}: {', '.join(cols)}")
    return "\n".join(lines)


DECOMPOSITION_PROMPT = """You are a SQL expert. Given a natural language question and the database schema, decompose the question into structured components.

Database schema:
{schema}

Question: {question}

Return ONLY a JSON object with these fields:
- "intent": what the query intends to do (one sentence)
- "tables": list of tables involved
- "columns": list of columns needed
- "filters": list of filter conditions (or empty list)
- "joins": list of join conditions (or empty list)
"""

SQL_GENERATION_PROMPT = """You are a SQL expert. Generate a PostgreSQL SELECT query based on the decomposition.

Database schema:
{schema}

Decomposition:
{decomposition}

Rules:
- Use ONLY SELECT queries
- Double-quote column names with mixed case (e.g., "customerName")
- Use table aliases for joins
- Do NOT use DELETE, DROP, UPDATE, INSERT

Return ONLY the SQL query, no explanations."""


def decompose_with_groq(question: str):
    try:
        client = _get_client()
        schema = fetch_schema()
        prompt = DECOMPOSITION_PROMPT.format(
            schema=_schema_summary(schema),
            question=question,
        )
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        text = resp.choices[0].message.content.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        return {"error": str(e), "question": question}


def generate_sql_with_groq(question: str, decomposition: dict):
    try:
        client = _get_client()
        schema = fetch_schema()
        prompt = SQL_GENERATION_PROMPT.format(
            schema=_schema_summary(schema),
            decomposition=json.dumps(decomposition, indent=2),
        )
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        sql = resp.choices[0].message.content.strip()
        sql = sql.replace("```sql", "").replace("```", "").strip()
        return sql
    except Exception as e:
        return None


def _keyword_fallback(question: str):
    q = question.lower().strip()
    for key, sql in _KNOWN_SQL.items():
        if q == key or q.startswith(key) or key.startswith(q):
            return sql
    for key, sql in _KNOWN_SQL.items():
        kw = key.split(" - ")[0] if " - " in key else key
        if q == kw or kw.startswith(q) or q.startswith(kw):
            return sql
    return None


def get_sql(question: str):
    known = _keyword_fallback(question)
    if known:
        return known, "rule"

    decomposition = decompose_with_groq(question)
    if decomposition and "error" not in decomposition:
        sql = generate_sql_with_groq(question, decomposition)
        if sql:
            sql = quote_sql(sql)
            return sql, "groq"

    known = _keyword_fallback(question)
    if known:
        return known, "rule"

    return None, "failed"
