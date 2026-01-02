from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from config import MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB, MYSQL_HOST

# Create a safe connection URL for SQLAlchemy
connection_url = URL.create(
    "mysql+pymysql",
    username=MYSQL_USER,
    password="Joyce@0411",   # use the REAL password here (Joyce@0411)
    host=MYSQL_HOST,
    port=3306,                 # default MySQL port
    database=MYSQL_DB,
)

# Create the engine
engine = create_engine(connection_url)


def save_to_db(company_id, pros, cons):
    """Insert ML analysis results into MySQL table 'analysis'."""
    try:
        with engine.connect() as conn:
            query = text("""
                INSERT INTO analysis (company_id, pros, cons)
                VALUES (:cid, :pros, :cons)
            """)

            conn.execute(query, {
                "cid": company_id,
                "pros": "; ".join(pros),
                "cons": "; ".join(cons)
            })

            conn.commit()
            print(f"✔ Saved analysis for {company_id}")

    except Exception as e:
        print(f"❌ Database error for {company_id}: {e}")
