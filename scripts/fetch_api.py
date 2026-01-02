import requests
import pandas as pd
from config import API_BASE_URL, API_KEY

def fetch_company_data(company_id):
    try:
        url = f"{API_BASE_URL}?id={company_id}&api_key={API_KEY}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        return data
    except Exception as e:
        print(f"Error fetching data for {company_id}: {e}")
        return None
def load_company_ids(filename="../data/Nifty100Companies.xlsx"):
    df = pd.read_excel(filename)
    first_column = df.columns[0]   # Take the FIRST column in the excel file
    return df[first_column].dropna().tolist()


if __name__ == "__main__":
    ids = load_company_ids()
    print(fetch_company_data(ids[0]))
