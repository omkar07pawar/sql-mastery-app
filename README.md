# SQL Mastery — Food Delivery Analytics Edition

## Included
- One selected database: `food_delivery_analytics`
- Database Explorer with table names, columns, and first five sample rows
- 20 daily business SQL challenges based on the supplied schema
- Sequential unlocking: the next question unlocks only after a correct result
- Read-only SELECT/WITH execution, including subqueries, CTEs, and window functions
- Daily progress saved locally in `progress.db`

## Setup
1. Extract the ZIP.
2. Create and activate a virtual environment:
   - Windows: `python -m venv .venv` then `.venv\\Scripts\\activate`
3. Install: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and enter your own MySQL password.
5. Ensure the database `food_delivery_analytics` exists and contains these tables:
   `customers`, `deliveries`, `delivery_partners`, `order_items`, `orders`, `restaurants`.
6. Run `python app.py`, then open `http://127.0.0.1:5000`.

## Important
- The app never creates, updates, or deletes data in your business database.
- It executes read-only queries and uses the same database to compute expected outputs.
- The daily set has 20 business tasks. A date-based seed changes question order and selected thresholds; it is a rotating template set, not unlimited AI-generated unique questions.
- MySQL 8.0+ is recommended for CTE and window-function challenges.
- Do not expose this local learning app to the public internet.
