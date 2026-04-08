"""
clean_transform.py
==================
Step 2 of the pipeline.
Reads raw CSVs, applies cleaning & transformation, outputs clean tables
ready to load into SQLite (or any SQL DB / Power BI).

Cleaning steps applied:
  - Standardise column names
  - Parse & validate date columns
  - Handle missing values
  - Remove duplicates
  - Type casting
  - Derived columns (year, month, quarter, week)
  - Customer RFM features (Recency, Frequency, Monetary)
  - Order-level margin %
"""

import pandas as pd
import numpy as np
import os
import sqlite3
from datetime import datetime

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR    = os.path.join(BASE_DIR, "data")
DB_PATH     = os.path.join(DATA_DIR, "sales_analytics.db")
SNAPSHOT    = datetime(2024, 12, 31)   # reference date for RFM recency


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def standardise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Lowercase + underscore column names."""
    df.columns = (
        df.columns.str.strip()
                  .str.lower()
                  .str.replace(r"[\s\-]+", "_", regex=True)
    )
    return df


# ─────────────────────────────────────────────
# CLEAN CUSTOMERS
# ─────────────────────────────────────────────
def clean_customers(path: str) -> pd.DataFrame:
    log("Cleaning customers...")
    df = pd.read_csv(path)
    df = standardise_columns(df)

    # Drop duplicates
    before = len(df)
    df.drop_duplicates(subset="customer_id", inplace=True)
    log(f"  Dropped {before - len(df)} duplicate customers.")

    # Parse dates
    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce")

    # Fill missing segments
    df["segment"] = df["segment"].fillna("Unknown")
    df["region"]  = df["region"].fillna("Unknown")

    # Validate age
    df["age"] = pd.to_numeric(df["age"], errors="coerce")
    df.loc[(df["age"] < 10) | (df["age"] > 100), "age"] = np.nan

    log(f"  Customers clean: {len(df)} rows.")
    return df


# ─────────────────────────────────────────────
# CLEAN PRODUCTS
# ─────────────────────────────────────────────
def clean_products(path: str) -> pd.DataFrame:
    log("Cleaning products...")
    df = pd.read_csv(path)
    df = standardise_columns(df)

    df.drop_duplicates(subset="product_id", inplace=True)

    # Ensure numeric prices
    for col in ["cost_price", "selling_price"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Derived: margin %
    df["margin_pct"] = ((df["selling_price"] - df["cost_price"]) /
                         df["selling_price"] * 100).round(2)

    # Drop rows with missing prices
    before = len(df)
    df.dropna(subset=["cost_price", "selling_price"], inplace=True)
    log(f"  Dropped {before - len(df)} products with missing prices.")
    log(f"  Products clean: {len(df)} rows.")
    return df


# ─────────────────────────────────────────────
# CLEAN ORDERS
# ─────────────────────────────────────────────
def clean_orders(path: str) -> pd.DataFrame:
    log("Cleaning orders...")
    df = pd.read_csv(path)
    df = standardise_columns(df)

    df.drop_duplicates(subset="order_id", inplace=True)

    # Parse dates
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df.dropna(subset=["order_date"], inplace=True)

    # Derived date columns
    df["year"]    = df["order_date"].dt.year
    df["month"]   = df["order_date"].dt.month
    df["month_name"] = df["order_date"].dt.strftime("%b")
    df["quarter"] = df["order_date"].dt.quarter.map({1:"Q1",2:"Q2",3:"Q3",4:"Q4"})
    df["week"]    = df["order_date"].dt.isocalendar().week.astype(int)
    df["day_of_week"] = df["order_date"].dt.day_name()

    # Numeric
    for col in ["quantity", "unit_price", "discount", "revenue", "cost", "profit"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Remove negative revenue / cost rows (data quality issue)
    before = len(df)
    df = df[(df["revenue"] >= 0) & (df["cost"] >= 0)]
    log(f"  Dropped {before - len(df)} orders with negative revenue/cost.")

    # Profit margin %
    df["profit_margin_pct"] = np.where(
        df["revenue"] > 0,
        (df["profit"] / df["revenue"] * 100).round(2),
        0
    )

    # Clip discount to [0, 1]
    df["discount"] = df["discount"].clip(0, 1)

    log(f"  Orders clean: {len(df)} rows.")
    return df


# ─────────────────────────────────────────────
# RFM TABLE
# ─────────────────────────────────────────────
def build_rfm(orders_df: pd.DataFrame) -> pd.DataFrame:
    log("Building RFM table...")

    delivered = orders_df[orders_df["status"] == "Delivered"].copy()

    rfm = delivered.groupby("customer_id").agg(
        last_order_date=("order_date", "max"),
        frequency=("order_id", "count"),
        monetary=("revenue", "sum"),
    ).reset_index()

    rfm["recency_days"] = (SNAPSHOT - rfm["last_order_date"]).dt.days

    # Score each dimension 1–5
    rfm["r_score"] = pd.qcut(rfm["recency_days"], 5, labels=[5,4,3,2,1]).astype(int)
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5,
                             labels=[1,2,3,4,5]).astype(int)
    rfm["m_score"] = pd.qcut(rfm["monetary"], 5, labels=[1,2,3,4,5]).astype(int)
    rfm["rfm_score"] = rfm["r_score"] + rfm["f_score"] + rfm["m_score"]

    # Segment labels
    def segment(row):
        if row["rfm_score"] >= 13:
            return "Champions"
        elif row["rfm_score"] >= 10:
            return "Loyal Customers"
        elif row["rfm_score"] >= 7:
            return "Potential Loyalists"
        elif row["rfm_score"] >= 4:
            return "At Risk"
        else:
            return "Lost"

    rfm["customer_segment"] = rfm.apply(segment, axis=1)
    rfm["monetary"] = rfm["monetary"].round(2)
    log(f"  RFM built for {len(rfm)} customers.")
    return rfm


# ─────────────────────────────────────────────
# MONTHLY KPI SUMMARY
# ─────────────────────────────────────────────
def build_monthly_kpi(orders_df: pd.DataFrame) -> pd.DataFrame:
    log("Building monthly KPI summary...")
    delivered = orders_df[orders_df["status"] == "Delivered"].copy()

    monthly = delivered.groupby(["year", "month", "month_name", "quarter"]).agg(
        total_revenue=("revenue", "sum"),
        total_cost=("cost", "sum"),
        total_profit=("profit", "sum"),
        total_orders=("order_id", "count"),
        unique_customers=("customer_id", "nunique"),
        avg_order_value=("revenue", "mean"),
        total_units_sold=("quantity", "sum"),
    ).reset_index()

    monthly["profit_margin_pct"] = (
        monthly["total_profit"] / monthly["total_revenue"] * 100
    ).round(2)

    # MoM revenue growth
    monthly.sort_values(["year","month"], inplace=True)
    monthly["prev_revenue"] = monthly["total_revenue"].shift(1)
    monthly["mom_growth_pct"] = (
        (monthly["total_revenue"] - monthly["prev_revenue"]) /
        monthly["prev_revenue"] * 100
    ).round(2)
    monthly.drop(columns="prev_revenue", inplace=True)

    monthly["total_revenue"]      = monthly["total_revenue"].round(2)
    monthly["total_profit"]       = monthly["total_profit"].round(2)
    monthly["avg_order_value"]    = monthly["avg_order_value"].round(2)
    log(f"  Monthly KPI: {len(monthly)} rows.")
    return monthly


# ─────────────────────────────────────────────
# SAVE TO SQLITE + CSV
# ─────────────────────────────────────────────
def save_all(customers, products, orders, rfm, monthly_kpi):
    log(f"Saving to SQLite: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)

    customers.to_sql("dim_customers", conn, if_exists="replace", index=False)
    products.to_sql("dim_products",   conn, if_exists="replace", index=False)
    orders.to_sql("fact_orders",      conn, if_exists="replace", index=False)
    rfm.to_sql("rfm_analysis",        conn, if_exists="replace", index=False)
    monthly_kpi.to_sql("monthly_kpi", conn, if_exists="replace", index=False)

    conn.close()
    log("  SQLite saved.")

    # Also save clean CSVs for Power BI import
    customers.to_csv(f"{DATA_DIR}/dim_customers.csv",   index=False)
    products.to_csv(f"{DATA_DIR}/dim_products.csv",     index=False)
    orders.to_csv(f"{DATA_DIR}/fact_orders.csv",        index=False)
    rfm.to_csv(f"{DATA_DIR}/rfm_analysis.csv",          index=False)
    monthly_kpi.to_csv(f"{DATA_DIR}/monthly_kpi.csv",   index=False)
    log("  Clean CSVs saved to /data/")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    customers  = clean_customers(f"{DATA_DIR}/customers_raw.csv")
    products   = clean_products(f"{DATA_DIR}/products_raw.csv")
    orders     = clean_orders(f"{DATA_DIR}/orders_raw.csv")
    rfm        = build_rfm(orders)
    monthly_kpi = build_monthly_kpi(orders)

    save_all(customers, products, orders, rfm, monthly_kpi)

    print("\n✅ Pipeline complete! Tables ready for SQL queries and Power BI.")
    print(f"   DB path : {DB_PATH}")
    print(f"   CSV path: {DATA_DIR}/")
