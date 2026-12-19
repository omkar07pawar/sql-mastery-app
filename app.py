import os, re, sqlite3, hashlib, random
from datetime import date
from flask import Flask, render_template, request, jsonify
import mysql.connector
from mysql.connector import Error

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
ROOT = os.path.dirname(os.path.abspath(__file__))
PROGRESS_DB = os.path.join(ROOT, "progress.db")
TARGET_DB = "food_delivery_analytics"

SCHEMA = {
    "customers": [("customer_id","int"),("customer_name","text"),("city","text"),("signup_date","text"),("age","int"),("gender","text")],
    "deliveries": [("delivery_id","int"),("order_id","int"),("delivery_partner_id","int"),("pickup_time","text"),("delivery_time","text"),("delivery_duration_min","int"),("delivery_rating","int")],
    "delivery_partners": [("delivery_partner_id","int"),("partner_name","text"),("city","text"),("vehicle_type","text")],
    "order_items": [("order_item_id","int"),("order_id","int"),("product_name","text"),("category","text"),("quantity","int"),("unit_price","int"),("discount_pct","double"),("line_total","double"),("total_price","int")],
    "orders": [("order_id","int"),("customer_id","int"),("restaurant_id","int"),("order_date","text"),("order_status","text"),("payment_method","text"),("delivery_fee","int"),("total_amount","double")],
    "restaurants": [("restaurant_id","int"),("restaurant_name","text"),("city","text"),("cuisine","text"),("rating","double")]
}

def init_progress():
    with sqlite3.connect(PROGRESS_DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS daily_questions (
            day TEXT NOT NULL, question_id INTEGER NOT NULL, solved INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0, last_sql TEXT, PRIMARY KEY(day, question_id))""")
init_progress()

def mysql_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST","127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT","3306")),
        user=os.getenv("MYSQL_USER","root"),
        password=os.getenv("MYSQL_PASSWORD",""),
        database=TARGET_DB,
        connection_timeout=8
    )

def normalize(rows):
    return sorted([tuple("" if x is None else str(x).strip() for x in row) for row in rows])

def safe_select(sql):
    s = sql.strip()
    if not s:
        return False, "Please enter a SQL query."
    if ";" in s.rstrip(";"):
        return False, "Only one SQL statement is allowed."
    if not re.match(r"^(SELECT|WITH)\b", s, re.I):
        return False, "Only SELECT queries are allowed."
    if re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|GRANT|REVOKE|CALL|LOAD_FILE|INTO\s+OUTFILE)\b", s, re.I):
        return False, "Only read-only SELECT/WITH queries are allowed."
    return True, ""

def query_rows(sql):
    ok, msg = safe_select(sql)
    if not ok:
        return {"ok":False,"error":msg}
    conn=None
    try:
        conn=mysql_connection()
        cur=conn.cursor()
        cur.execute(sql)
        if cur.description is None:
            return {"ok":False,"error":"Your query did not return rows."}
        cols=[x[0] for x in cur.description]
        rows=cur.fetchall()
        return {"ok":True,"columns":cols,"rows":[list(r) for r in rows]}
    except Error as e:
        return {"ok":False,"error":str(e)}
    finally:
        if conn and conn.is_connected():
            conn.close()

def daily_seed():
    return int(hashlib.sha256(date.today().isoformat().encode()).hexdigest()[:8],16)

def build_questions():
    # A daily set of 20 business challenges. The daily seed rotates question order
    # and changes business thresholds; question history is stored separately by date.
    rng=random.Random(daily_seed())
    amount_cut=rng.choice([500,750,1000,1500,2000])
    min_orders=rng.choice([2,3,4,5])
    min_rating=rng.choice([3,4])
    min_duration=rng.choice([30,35,40,45])
    age_cut=rng.choice([25,30,35,40])
    limit_n=rng.choice([5,7,10])
    tasks=[
      ("Revenue by payment method","Easy","orders","Return each payment method and its total order revenue. Name the revenue column total_revenue and sort highest first.",
       "SELECT payment_method, ROUND(SUM(total_amount),2) AS total_revenue FROM orders GROUP BY payment_method ORDER BY total_revenue DESC",
       "orders","payment_method, total_amount"),
      ("Orders by status","Easy","orders","Show the number of orders in each order_status. Return order_status and order_count.",
       "SELECT order_status, COUNT(*) AS order_count FROM orders GROUP BY order_status ORDER BY order_count DESC",
       "orders","order_status"),
      ("Restaurant count by city","Easy","restaurants","Show how many restaurants operate in each city. Sort from most restaurants to fewest.",
       "SELECT city, COUNT(*) AS restaurant_count FROM restaurants GROUP BY city ORDER BY restaurant_count DESC",
       "restaurants","city"),
      ("Average rating by cuisine","Easy","restaurants","Calculate the average restaurant rating for each cuisine. Show cuisines with the highest average rating first.",
       "SELECT cuisine, ROUND(AVG(rating),2) AS avg_rating FROM restaurants GROUP BY cuisine ORDER BY avg_rating DESC",
       "restaurants","cuisine, rating"),
      ("Top selling product categories","Easy","order_items","Find total units sold in each product category. Return category and units_sold.",
       "SELECT category, SUM(quantity) AS units_sold FROM order_items GROUP BY category ORDER BY units_sold DESC",
       "order_items","category, quantity"),
      ("Customer order counts","Easy","customers, orders","For every customer who has placed an order, show customer_id, customer_name and number of orders.",
       "SELECT c.customer_id, c.customer_name, COUNT(o.order_id) AS order_count FROM customers c JOIN orders o ON c.customer_id=o.customer_id GROUP BY c.customer_id,c.customer_name ORDER BY order_count DESC",
       "customers, orders","customers: customer_id, customer_name; orders: customer_id, order_id"),
      ("High-value orders","Easy","orders","Return order_id, customer_id and total_amount for orders above {amount_cut}. Sort by total_amount descending.",
       f"SELECT order_id, customer_id, total_amount FROM orders WHERE total_amount > {amount_cut} ORDER BY total_amount DESC",
       "orders","order_id, customer_id, total_amount"),
      ("Delivery duration summary","Medium","deliveries","Show average delivery duration and number of deliveries for each delivery_partner_id. Sort by average duration fastest first.",
       "SELECT delivery_partner_id, ROUND(AVG(delivery_duration_min),2) AS avg_duration, COUNT(*) AS delivery_count FROM deliveries GROUP BY delivery_partner_id ORDER BY avg_duration",
       "deliveries","delivery_partner_id, delivery_duration_min"),
      ("Customers with no orders","Medium","customers, orders","Find customer_id and customer_name for customers who have never placed an order.",
       "SELECT c.customer_id,c.customer_name FROM customers c LEFT JOIN orders o ON c.customer_id=o.customer_id WHERE o.order_id IS NULL ORDER BY c.customer_id",
       "customers, orders","customers: customer_id, customer_name; orders: customer_id"),
      ("Top restaurants by revenue","Medium","restaurants, orders","Calculate total order revenue for each restaurant. Return restaurant_id, restaurant_name and revenue, highest first.",
       "SELECT r.restaurant_id,r.restaurant_name,ROUND(SUM(o.total_amount),2) AS revenue FROM restaurants r JOIN orders o ON r.restaurant_id=o.restaurant_id GROUP BY r.restaurant_id,r.restaurant_name ORDER BY revenue DESC",
       "restaurants, orders","restaurants: restaurant_id, restaurant_name; orders: restaurant_id, total_amount"),
      ("Customers with repeat orders","Medium","customers, orders","Find customers who placed at least {min_orders} orders. Return customer_id, customer_name and order_count.",
       f"SELECT c.customer_id,c.customer_name,COUNT(o.order_id) AS order_count FROM customers c JOIN orders o ON c.customer_id=o.customer_id GROUP BY c.customer_id,c.customer_name HAVING COUNT(o.order_id)>={min_orders} ORDER BY order_count DESC",
       "customers, orders","customers: customer_id, customer_name; orders: customer_id, order_id"),
      ("Product revenue by category","Medium","order_items","Calculate total line_total for each category. Return category and category_revenue.",
       "SELECT category,ROUND(SUM(line_total),2) AS category_revenue FROM order_items GROUP BY category ORDER BY category_revenue DESC",
       "order_items","category, line_total"),
      ("Orders above average order value","Medium","orders","Find orders whose total_amount is greater than the average order amount. Return order_id, customer_id and total_amount.",
       "SELECT order_id,customer_id,total_amount FROM orders WHERE total_amount>(SELECT AVG(total_amount) FROM orders) ORDER BY total_amount DESC",
       "orders","order_id, customer_id, total_amount"),
      ("Restaurants rated above cuisine average","Medium","restaurants","Find restaurants whose rating is higher than the average rating for their own cuisine. Return restaurant_name, cuisine and rating.",
       "SELECT r.restaurant_name,r.cuisine,r.rating FROM restaurants r WHERE r.rating>(SELECT AVG(r2.rating) FROM restaurants r2 WHERE r2.cuisine=r.cuisine) ORDER BY r.rating DESC",
       "restaurants","restaurant_name, cuisine, rating"),
      ("Delivery partners and completed deliveries","Medium","delivery_partners, deliveries","Show each delivery partner's name and number of deliveries. Include partners with zero deliveries.",
       "SELECT p.delivery_partner_id,p.partner_name,COUNT(d.delivery_id) AS delivery_count FROM delivery_partners p LEFT JOIN deliveries d ON p.delivery_partner_id=d.delivery_partner_id GROUP BY p.delivery_partner_id,p.partner_name ORDER BY delivery_count DESC",
       "delivery_partners, deliveries","delivery_partners: delivery_partner_id, partner_name; deliveries: delivery_partner_id, delivery_id"),
      ("Slow deliveries","Medium","deliveries","Find deliveries taking longer than {min_duration} minutes. Return delivery_id, order_id and delivery_duration_min.",
       f"SELECT delivery_id,order_id,delivery_duration_min FROM deliveries WHERE delivery_duration_min>{min_duration} ORDER BY delivery_duration_min DESC",
       "deliveries","delivery_id, order_id, delivery_duration_min"),
      ("Customer lifetime spend","Hard","customers, orders","Calculate each customer's total spend. Return customer_id, customer_name and lifetime_spend, including customers with no orders (show zero).",
       "SELECT c.customer_id,c.customer_name,COALESCE(ROUND(SUM(o.total_amount),2),0) AS lifetime_spend FROM customers c LEFT JOIN orders o ON c.customer_id=o.customer_id GROUP BY c.customer_id,c.customer_name ORDER BY lifetime_spend DESC",
       "customers, orders","customers: customer_id, customer_name; orders: customer_id, total_amount"),
      ("Rank restaurants within each city","Hard","restaurants","Rank restaurants within each city by rating, highest first. Return restaurant_name, city, rating and city_rank.",
       "SELECT restaurant_name,city,rating,DENSE_RANK() OVER(PARTITION BY city ORDER BY rating DESC) AS city_rank FROM restaurants",
       "restaurants","restaurant_name, city, rating"),
      ("Customers spending above city average","Hard","customers, orders","Find customers whose total spend is greater than the average customer spend in their city. Return customer_id, customer_name, city and total_spend.",
       "WITH customer_spend AS (SELECT c.customer_id,c.customer_name,c.city,COALESCE(SUM(o.total_amount),0) AS total_spend FROM customers c LEFT JOIN orders o ON c.customer_id=o.customer_id GROUP BY c.customer_id,c.customer_name,c.city) SELECT customer_id,customer_name,city,ROUND(total_spend,2) AS total_spend FROM customer_spend cs WHERE total_spend>(SELECT AVG(cs2.total_spend) FROM customer_spend cs2 WHERE cs2.city=cs.city) ORDER BY total_spend DESC",
       "customers, orders","customers: customer_id, customer_name, city; orders: customer_id, total_amount"),
      ("Top {limit_n} products by units sold","Hard","order_items","Find the top {limit_n} products by total quantity sold. Return product_name and units_sold.",
       f"SELECT product_name,SUM(quantity) AS units_sold FROM order_items GROUP BY product_name ORDER BY units_sold DESC LIMIT {limit_n}",
       "order_items","product_name, quantity"),
    ]
    # Date-seeded order shuffle makes the daily challenge sequence different.
    rng.shuffle(tasks)
    qs=[]
    for i,t in enumerate(tasks,1):
        title,diff,tables,desc,expected,_,cols=t
        desc=desc.format(amount_cut=amount_cut,min_orders=min_orders,min_rating=min_rating,min_duration=min_duration,age_cut=age_cut,limit_n=limit_n)
        title=title.format(amount_cut=amount_cut,min_orders=min_orders,min_rating=min_rating,min_duration=min_duration,age_cut=age_cut,limit_n=limit_n)
        qs.append({"id":i,"title":title,"difficulty":diff,"tables":tables,"description":desc,"expected_sql":expected,
                   "columns":cols})
    return qs

def get_progress(day):
    with sqlite3.connect(PROGRESS_DB) as con:
        rows=con.execute("SELECT question_id,solved,attempts FROM daily_questions WHERE day=?",(day,)).fetchall()
    return {r[0]:{"solved":bool(r[1]),"attempts":r[2]} for r in rows}

@app.route("/")
def index():
    return render_template("index.html")

@app.get("/api/questions")
def questions():
    day=date.today().isoformat()
    qs=build_questions()
    progress=get_progress(day)
    for q in qs:
        q.update(progress.get(q["id"],{"solved":False,"attempts":0}))
    return jsonify({"date":day,"questions":qs})

@app.get("/api/progress")
def progress():
    day=date.today().isoformat()
    p=get_progress(day)
    solved=sum(1 for x in p.values() if x["solved"])
    attempts=sum(x["attempts"] for x in p.values())
    return jsonify({"solved":solved,"total":20,"attempts":attempts,"percent":round(solved/20*100)})

@app.get("/api/schema")
def schema():
    conn=None
    try:
        conn=mysql_connection()
        cur=conn.cursor()
        cur.execute("SHOW TABLES")
        tables=[r[0] for r in cur.fetchall()]
        result=[]
        for table in tables:
            if table not in SCHEMA:
                continue
            cur.execute(f"DESCRIBE `{table}`")
            cols=[{"name":r[0],"type":r[1],"nullable":r[2]} for r in cur.fetchall()]
            cur.execute(f"SELECT * FROM `{table}` LIMIT 5")
            names=[d[0] for d in cur.description]
            rows=[[str(v) if v is not None else None for v in row] for row in cur.fetchall()]
            result.append({"name":table,"columns":cols,"sample_columns":names,"sample_rows":rows})
        return jsonify({"database":TARGET_DB,"tables":result})
    except Error as e:
        return jsonify({"error":str(e),"database":TARGET_DB}),500
    finally:
        if conn and conn.is_connected(): conn.close()

@app.post("/api/run")
def run():
    data=request.get_json(force=True)
    qid=int(data.get("question_id",0))
    sql=data.get("sql","")
    day=date.today().isoformat()
    q=next((x for x in build_questions() if x["id"]==qid),None)
    if not q: return jsonify({"ok":False,"error":"Question not found."}),404
    with sqlite3.connect(PROGRESS_DB) as con:
        row=con.execute("SELECT solved FROM daily_questions WHERE day=? AND question_id=?",(day,qid)).fetchone()
        # Sequential unlocking: a question can only be attempted after all earlier questions are solved.
        if qid>1:
            prior=con.execute("SELECT COUNT(*) FROM daily_questions WHERE day=? AND question_id<? AND solved=1",(day,qid)).fetchone()[0]
            if prior < qid-1:
                return jsonify({"ok":False,"error":"Solve the previous question first to unlock this one."}),403
    result=query_rows(sql)
    with sqlite3.connect(PROGRESS_DB) as con:
        con.execute("""INSERT INTO daily_questions(day,question_id,solved,attempts,last_sql) VALUES(?,?,0,1,?)
        ON CONFLICT(day,question_id) DO UPDATE SET attempts=attempts+1,last_sql=excluded.last_sql""",(day,qid,sql))
    if result["ok"]:
        expected=query_rows(q["expected_sql"])
        if not expected["ok"]:
            result={"ok":False,"error":"Could not validate this question against the database: "+expected.get("error","")}
        else:
            passed=normalize(result["rows"])==normalize(expected["rows"])
            result["passed"]=passed
            result["message"]="Correct! Next question unlocked." if passed else "Query ran successfully, but the result does not match the expected output. Try again."
            if passed:
                with sqlite3.connect(PROGRESS_DB) as con:
                    con.execute("UPDATE daily_questions SET solved=1 WHERE day=? AND question_id=?",(day,qid))
    return jsonify(result)

@app.get("/api/health")
def health():
    try:
        c=mysql_connection()
        c.close()
        return jsonify({"connected":True,"database":TARGET_DB})
    except Exception as e:
        return jsonify({"connected":False,"database":TARGET_DB,"error":str(e)})

if __name__=="__main__":
    app.run(debug=True,port=5000)
