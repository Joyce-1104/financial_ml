"""
FINAL COMBINED SCRIPT
Machine Learning Financial Analysis Project
-------------------------------------------

What this script does:
1. Reads company IDs from an Excel file (Nifty100Companies).
2. Fetches Balance Sheet, P&L, Cashflow, and Analysis data from the API.
3. Extracts key metrics and classifies them into Pros (>10%) and Cons (<10%).
4. Saves up to 3 Pros and 3 Cons per company into MySQL table: ml.
5. Prints real-time analysis to the terminal.

Required packages:
    pip install pandas requests SQLAlchemy mysql-connector-python openpyxl
"""

import os
import re
import time
import logging
from typing import Dict, Any, List, Tuple, Optional

import pandas as pd
import requests
from sqlalchemy import create_engine, MetaData, Table
from sqlalchemy.exc import SQLAlchemyError

# ------------------------- CONFIGURATION -------------------------------- #

# 1. API CONFIG
BASE_URL = "https://bluemutualfund.in/server/api/company.php"
API_KEY = "ghfkffu6378382826hhdjgk"

# 2. EXCEL CONFIG
# Path to your Nifty100Companies Excel file
COMPANY_EXCEL_PATH = "Nifty100Companies.xlsx"   # <-- change if needed

# 3. MYSQL CONFIG
# Update these values as per your local / server DB
DB_USER = "root"          # <-- change
DB_PASSWORD = "Joyce%400411"  # <-- change
DB_HOST = "localhost"     # <-- change
DB_PORT = "3306"          # <-- change
DB_NAME = "ml"  # <-- change      # pre-existing table

# 4. RUNTIME CONFIG
MAX_COMPANIES_TO_PROCESS = 100  # Analyze first 100 companies


# --------------------------- LOGGING SETUP ------------------------------- #

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


# --------------------------- HELPER FUNCTIONS ---------------------------- #

def create_db_engine():
    """Create SQLAlchemy engine for MySQL."""
    connection_url = f"mysql+mysqlconnector://root:Joyce%400411@localhost:3306/ml"

    engine = create_engine(connection_url, echo=False, pool_recycle=3600)
    return engine


def load_ml_table(engine):
    """
    Reflect the existing 'ml' table from the database.

    EXPECTED MINIMUM COLUMNS in ml:
        - company_id (VARCHAR)
        - company_name (VARCHAR)
        - pros (TEXT)
        - cons (TEXT)

    If your schema has different column names/extra columns, update the insert
    statement in save_analysis_to_db() accordingly.
    """
    metadata = MetaData()
    ml_table = Table("ml", metadata, autoload_with=engine)
    return ml_table


def read_company_ids_from_excel(path: str, limit: Optional[int] = None) -> List[str]:
    """
    Read company IDs from the Excel file.

    This function assumes:
        - The first column contains the company IDs (e.g., TCS, HDFCBANK).
    If your Excel has a specific column like 'Symbol' or 'Company ID',
    you can replace the logic accordingly.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Excel file not found: {path}")

    df = pd.read_excel(path)
    if df.empty:
        raise ValueError("Excel file is empty or invalid.")

    # Use the first column as company IDs, drop NaN, and ensure string
    first_col_name = df.columns[0]
    company_ids = (
        df[first_col_name]
        .dropna()
        .astype(str)
        .str.strip()
        .tolist()
    )

    if limit is not None:
        company_ids = company_ids[:limit]

    logging.info(f"Loaded {len(company_ids)} company IDs from Excel.")
    return company_ids


def fetch_company_data(company_id: str) -> Dict[str, Any]:
    """Call the financial API for a given company ID and return the JSON."""
    params = {
        "id": company_id,
        "api_key": API_KEY,
    }
    try:
        response = requests.get(BASE_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        return data
    except (requests.RequestException, ValueError) as e:
        logging.error(f"Error fetching data for {company_id}: {e}")
        return {}


def parse_percentage(text: Optional[str]) -> Optional[float]:
    """Extract the first percentage number from a string like '5 Years: 11%'."""
    if not text or not isinstance(text, str):
        return None
    match = re.search(r"([\d.]+)\s*%", text)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def extract_metrics(company_json: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """
    Extract key metrics for ML classification from the API JSON.

    Metrics extracted:
        - sales_growth_5y
        - sales_growth_10y
        - profit_growth_5y
        - roe_3y
        - dividend_payout_last_year
        - debt_to_equity_latest
    """
    metrics = {
        "sales_growth_5y": None,
        "sales_growth_10y": None,
        "profit_growth_5y": None,
        "roe_3y": None,
        "dividend_payout_last_year": None,
        "debt_to_equity_latest": None,
    }

    data_block = company_json.get("data", {})
    analysis_list = data_block.get("analysis", [])
    profitloss_list = data_block.get("profitandloss", [])
    balancesheet_list = data_block.get("balancesheet", [])

    # ---- From "analysis" block ---- #
    for row in analysis_list:
        cg_sales = row.get("compounded_sales_growth")
        cg_profit = row.get("compounded_profit_growth")
        roe_text = row.get("roe", "")

        if "5 Years" in str(cg_sales or ""):
            metrics["sales_growth_5y"] = parse_percentage(cg_sales)
        if "10 Years" in str(cg_sales or ""):
            metrics["sales_growth_10y"] = parse_percentage(cg_sales)

        if "5 Years" in str(cg_profit or ""):
            metrics["profit_growth_5y"] = parse_percentage(cg_profit)

        if "3 Years" in roe_text:
            metrics["roe_3y"] = parse_percentage(roe_text)

    # ---- From "profitandloss" block ---- #
    # Use the last NON 'TTM' row as "last year"
    last_year_row = None
    for row in reversed(profitloss_list):
        if str(row.get("year")).strip().upper() != "TTM":
            last_year_row = row
            break

    if last_year_row:
        metrics["dividend_payout_last_year"] = parse_percentage(
            str(last_year_row.get("dividend_payout"))
        )

    # ---- From "balancesheet" block ---- #
    # Use the last row as the latest snapshot
    if balancesheet_list:
        latest_bs = balancesheet_list[-1]
        try:
            equity_capital = float(str(latest_bs.get("equity_capital", "0")).replace(",", ""))
            reserves = float(str(latest_bs.get("reserves", "0")).replace(",", ""))
            borrowings = float(str(latest_bs.get("borrowings", "0")).replace(",", ""))

            total_equity = equity_capital + reserves
            if total_equity > 0:
                metrics["debt_to_equity_latest"] = borrowings / total_equity
        except ValueError:
            # If parsing fails, keep as None
            pass

    return metrics


def generate_pros_cons(company_name: str, metrics: Dict[str, Optional[float]]) -> Tuple[List[str], List[str]]:
    """
    Generate up to 3 pros and 3 cons based on numeric thresholds.

    RULE:
        - Values > 10% => Pros
        - Values < 10% => Cons
    """
    pros: List[str] = []
    cons: List[str] = []

    sales_5 = metrics.get("sales_growth_5y")
    profit_5 = metrics.get("profit_growth_5y")
    roe_3 = metrics.get("roe_3y")
    div_last = metrics.get("dividend_payout_last_year")
    d_e = metrics.get("debt_to_equity_latest")

    # ---- SALES GROWTH (5 YEARS) ---- #
    if sales_5 is not None:
        if sales_5 > 10:
            pros.append(
                f"{company_name} has delivered good sales growth of {sales_5:.2f}% over the past five years."
            )
        else:
            cons.append(
                f"{company_name} has delivered poor sales growth of {sales_5:.2f}% over the past five years."
            )

    # ---- PROFIT GROWTH (5 YEARS) ---- #
    if profit_5 is not None:
        if profit_5 > 10:
            pros.append(
                f"{company_name} has delivered good profit growth of {profit_5:.2f}% over the past five years."
            )
        else:
            cons.append(
                f"{company_name} has delivered weak profit growth of only {profit_5:.2f}% over the past five years."
            )

    # ---- ROE (3 YEARS) ---- #
    if roe_3 is not None:
        if roe_3 > 10:
            pros.append(
                f"{company_name} has a strong return on equity (ROE) track record: 3-year ROE {roe_3:.2f}%."
            )
        else:
            cons.append(
                f"{company_name} has a low return on equity (ROE) of {roe_3:.2f}% over the last 3 years."
            )

    # ---- DIVIDEND PAYOUT ---- #
    if div_last is not None:
        if div_last > 10:
            pros.append(
                f"{company_name} has been maintaining a healthy dividend payout of {div_last:.2f}%."
            )
        elif div_last == 0:
            cons.append(
                f"{company_name} is not paying out dividends currently."
            )

    # ---- DEBT / LEVERAGE ---- #
    if d_e is not None:
        if d_e < 0.1:
            pros.append(f"{company_name} is almost debt-free (Debt-to-Equity ratio: {d_e:.2f}).")
        elif d_e > 1.0:
            cons.append(f"{company_name} has a high Debt-to-Equity ratio of {d_e:.2f}.")

    # Deduplicate while preserving order
    def dedup_keep_order(items: List[str]) -> List[str]:
        seen = set()
        result = []
        for it in items:
            if it not in seen:
                seen.add(it)
                result.append(it)
        return result

    pros = dedup_keep_order(pros)
    cons = dedup_keep_order(cons)

    # limit to 3 each
    return pros[:3], cons[:3]


def save_analysis_to_db(engine, ml_table, company_id, company_name, pros, cons):

    pros_text = "\n".join(pros)
    cons_text = "\n".join(cons)

    conn = engine.connect()
    trans = conn.begin()

    try:
        # Try UPDATE first
        result = conn.execute(
            ml_table.update()
            .where(ml_table.c.company_id == company_id)
            .values(
                company_name=company_name,
                pros=pros_text,
                cons=cons_text
            )
        )

        # If 0 rows updated → INSERT new record
        if result.rowcount == 0:
            conn.execute(
                ml_table.insert().values(
                    company_id=company_id,
                    company_name=company_name,
                    pros=pros_text,
                    cons=cons_text
                )
            )

        trans.commit()
        logging.info(f"Inserted/Updated: {company_id}")

    except Exception as e:
        trans.rollback()
        logging.error(f"[DB ERROR] {company_id} → {e}")

    finally:
        conn.close()

    """
    Insert or update the ML analysis in the 'ml' table.

    This function assumes:
        - Columns exist: company_id, company_name, pros, cons
        - 'pros' and 'cons' are TEXT, and we join multiple lines with newline.
    If your schema is different, adjust the insert/update logic here.
    """
    pros_text = "\n".join(f"- {p}" for p in pros) if pros else ""
    cons_text = "\n".join(f"- {c}" for c in cons) if cons else ""

    values = {
        "company_id": company_id,
        "company_name": company_name,
        "pros": pros_text,
        "cons": cons_text,
    }

    conn = engine.connect()
    trans = conn.begin()
    try:
        # Upsert-style logic:
        # 1. Try update existing record by company_id
        update_stmt = (
            ml_table.update()
            .where(ml_table.c.company_id == company_id)
            .values(**values)
        )
        result = conn.execute(update_stmt)

        # 2. If no rows updated, insert a new one
        if result.rowcount == 0:
            insert_stmt = ml_table.insert().values(**values)
            conn.execute(insert_stmt)

        trans.commit()
        logging.info(f"Saved analysis for {company_id} into DB.")
    except SQLAlchemyError as e:
        trans.rollback()
        logging.error(f"DB error for {company_id}: {e}")
    finally:
        conn.close()


def process_company(engine, ml_table, company_id: str):
    """End-to-end processing for a single company."""
    logging.info(f"Processing company: {company_id}")

    # 1) Fetch data
    company_json = fetch_company_data(company_id)
    if not company_json:
        logging.warning(f"No data returned for {company_id}. Skipping.")
        return

    company_info = company_json.get("company", {})
    company_name = company_info.get("company_name", company_id)

    # 2) Extract numeric metrics
    metrics = extract_metrics(company_json)

    # 3) Generate Pros and Cons
    pros, cons = generate_pros_cons(company_name, metrics)

    # 4) Print to terminal (real-time analysis)
    print("\n" + "=" * 80)
    print(f"Company ID   : {company_id}")
    print(f"Company Name : {company_name}")
    print("-" * 80)
    print("Pros:")
    if pros:
        for p in pros:
            print(f"  • {p}")
    else:
        print("  • No strong pros detected based on current thresholds.")

    print("\nCons:")
    if cons:
        for c in cons:
            print(f"  • {c}")
    else:
        print("  • No major cons detected based on current thresholds.")
    print("=" * 80 + "\n")

    # 5) Save to MySQL
    save_analysis_to_db(engine, ml_table, company_id, company_name, pros, cons)


def main():
    logging.info("Starting Machine Learning Financial Analysis Project (Final Script).")

    # 1) Create DB engine and reflect ml table
    engine = create_db_engine()
    ml_table = load_ml_table(engine)

    # 2) Load company IDs from Excel
    company_ids = read_company_ids_from_excel(
        COMPANY_EXCEL_PATH, limit=MAX_COMPANIES_TO_PROCESS
    )

    # 3) Process each company one by one
    for idx, cid in enumerate(company_ids, start=1):
        logging.info(f"[{idx}/{len(company_ids)}] Running analysis for {cid}...")
        process_company(engine, ml_table, cid)
        # Small delay to be nice to the API server (optional)
        time.sleep(0.5)

    logging.info("All companies processed. ML analysis populated in MySQL 'ml' table.")
    logging.info("You can now view the results in the web app pages.")


if __name__ == "__main__":
    main()
