from fetch_api import fetch_company_data, load_company_ids
from process_ml import analyze_financial_data
from db_save import save_to_db
import time

def run_pipeline():
    company_ids = load_company_ids()

    for cid in company_ids:
        print(f"\n🔍 Fetching data for {cid}...")
        data = fetch_company_data(cid)

        if not data:
            continue

        print("🤖 Running ML analysis...")
        pros, cons = analyze_financial_data(data, cid)

        print("💾 Saving to MySQL...")
        save_to_db(cid, pros, cons)

        print("✅ Completed:", cid)
        print("------------------------------")
        time.sleep(1)

if __name__ == "__main__":
    run_pipeline()
