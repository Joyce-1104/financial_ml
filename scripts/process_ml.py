import pandas as pd
from sklearn.preprocessing import MinMaxScaler

def analyze_financial_data(data, company_id):
    """Generate ML insights (simple ML + rule-based scoring)."""

    # Convert API data into dataframe (example: Profit growth, ROE, Debt ratio, Dividend payout)
    metrics = {
        "roe": float(data.get("roe", 0)),
        "profit_growth": float(data.get("profit_growth", 0)),
        "sales_growth": float(data.get("sales_growth", 0)),
        "dividend_payout": float(data.get("dividend_payout", 0)),
        "debt_reduction": float(data.get("debt_reduction", 0))
    }

    df = pd.DataFrame([metrics])

    # Machine Learning normalization (optional)
    scaler = MinMaxScaler()
    df_scaled = scaler.fit_transform(df)

    # --- PROS & CONS LOGIC ---
    pros_list = []
    cons_list = []

    for key, value in metrics.items():
        if value > 10:
            pros_list.append(f"{company_id} shows strong {key.replace('_',' ')}: {value}%")
        else:
            cons_list.append(f"{company_id} has weak {key.replace('_',' ')}: {value}%")

    return pros_list[:3], cons_list[:3]
