from flask import Flask, render_template, request
from sqlalchemy import create_engine, text
import urllib.parse

app = Flask(__name__)

# -------------------------
# DATABASE CONNECTION
# -------------------------
DB_USER = "root"
DB_PASSWORD = urllib.parse.quote_plus("your@password")   # IMPORTANT: encode @, #, !
DB_HOST = "localhost"
DB_NAME = "ml"

engine = create_engine(
    f"mysql+mysqlconnector://root:Joyce%400411@localhost:3306/ml")

# -------------------------
# HOME PAGE → Show all companies
# -------------------------
@app.route('/')
def index():
    with engine.connect() as conn:
        result = conn.execute(text("SELECT company_id, company_name FROM ml"))
        companies = [ {"company_id": row.company_id, "company_name": row.company_name } for row in result ]


    return render_template("index.html", companies=companies)

# -------------------------
# COMPANY PAGE → Show analysis, metrics, pros/cons
# -------------------------
@app.route("/company/<cid>")
def company(cid):
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT company_id, company_name, pros, cons
            FROM ml
            WHERE company_id = :cid
        """), {"cid": cid})

        row = result.fetchone()
        if not row:
            return "Company not found", 404

        pros_list = [p.strip() for p in row.pros.split("\n") if p.strip()] if row.pros else []
        cons_list = [c.strip() for c in row.cons.split("\n") if c.strip()] if row.cons else []

        data = {
            "company_id": row.company_id,
            "company_name": row.company_name,
            "pros": pros_list,
            "cons": cons_list
        }

    return render_template("company.html", data=data)

# -------------------------
# RUN APP
# -------------------------
if __name__ == "__main__":
    app.run(debug=True)
