"""
generate_data.py
================
Generates realistic synthetic sales & customer data for the analytics pipeline.
Run this first to create the raw CSV files in ../data/
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os

random.seed(42)
np.random.seed(42)

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
N_CUSTOMERS   = 1000
N_PRODUCTS    = 50
N_ORDERS      = 8000
START_DATE    = datetime(2022, 1, 1)
END_DATE      = datetime(2024, 12, 31)
OUTPUT_DIR    = os.path.join(os.path.dirname(__file__), "..", "data")

REGIONS       = ["North", "South", "East", "West"]
SEGMENTS      = ["Consumer", "Corporate", "Home Office"]
CATEGORIES    = {
    "Technology":  ["Laptop", "Monitor", "Keyboard", "Mouse", "Headset",
                    "Webcam", "Tablet", "Printer", "USB Hub", "SSD"],
    "Furniture":   ["Chair", "Desk", "Bookshelf", "Cabinet", "Sofa",
                    "Lamp", "Table", "Whiteboard", "Drawer", "Shelf"],
    "Office Supplies": ["Pen Set", "Notebook", "Stapler", "Folder",
                        "Sticky Notes", "Scissors", "Tape", "Marker",
                        "Binder", "Calculator"],
    "Clothing":    ["T-Shirt", "Jacket", "Shoes", "Jeans", "Scarf",
                    "Socks", "Cap", "Belt", "Gloves", "Backpack"],
    "Electronics": ["Smartwatch", "Phone Stand", "Charger", "Power Bank",
                    "Bluetooth Speaker", "Earbuds", "Smart Bulb",
                    "Extension Cord", "Cable", "Adapter"],
}
PAYMENT_METHODS = ["Credit Card", "Debit Card", "UPI", "Net Banking", "Cash"]
STATUS_WEIGHTS  = [0.80, 0.10, 0.05, 0.05]   # Delivered, Returned, Cancelled, Pending


# ─────────────────────────────────────────────
# CUSTOMERS
# ─────────────────────────────────────────────
def generate_customers():
    first_names = ["Aarav","Vivaan","Ananya","Diya","Rohan","Priya","Karan",
                   "Neha","Arjun","Pooja","Rahul","Sneha","Vikram","Meera",
                   "Siddharth","Kavya","Harsh","Ishaan","Naina","Aditya",
                   "Riya","Kunal","Shruti","Amit","Divya"]
    last_names  = ["Sharma","Patel","Singh","Gupta","Shah","Mehta","Joshi",
                   "Verma","Nair","Iyer","Reddy","Kumar","Malhotra","Chopra",
                   "Desai","Jain","Rao","Mishra","Dubey","Trivedi"]
    cities      = ["Mumbai","Delhi","Bangalore","Hyderabad","Ahmedabad",
                   "Chennai","Kolkata","Surat","Pune","Jaipur",
                   "Lucknow","Kanpur","Nagpur","Indore","Bhopal"]

    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        signup = START_DATE + timedelta(days=random.randint(0, 300))
        customers.append({
            "customer_id":   f"CUST{i:04d}",
            "name":          f"{random.choice(first_names)} {random.choice(last_names)}",
            "email":         f"customer{i}@example.com",
            "segment":       random.choice(SEGMENTS),
            "region":        random.choice(REGIONS),
            "city":          random.choice(cities),
            "signup_date":   signup.strftime("%Y-%m-%d"),
            "age":           random.randint(20, 65),
        })
    return pd.DataFrame(customers)


# ─────────────────────────────────────────────
# PRODUCTS
# ─────────────────────────────────────────────
def generate_products():
    products = []
    pid = 1
    for cat, items in CATEGORIES.items():
        for item in items:
            base_price = {
                "Technology": random.uniform(3000, 80000),
                "Furniture":  random.uniform(1500, 25000),
                "Office Supplies": random.uniform(50, 1500),
                "Clothing":   random.uniform(300, 5000),
                "Electronics": random.uniform(500, 15000),
            }[cat]
            products.append({
                "product_id":   f"PROD{pid:03d}",
                "product_name": item,
                "category":     cat,
                "cost_price":   round(base_price * 0.6, 2),
                "selling_price": round(base_price, 2),
            })
            pid += 1
    return pd.DataFrame(products)


# ─────────────────────────────────────────────
# ORDERS
# ─────────────────────────────────────────────
def generate_orders(customers_df, products_df):
    cust_ids = customers_df["customer_id"].tolist()
    prod_ids = products_df["product_id"].tolist()
    date_range = (END_DATE - START_DATE).days

    # Simulate seasonality: higher orders in Q4
    def weighted_date():
        month_weights = [1,1,1,1,1,1,1,1,1.5,1.8,2.5,2.8]
        d = START_DATE + timedelta(days=random.randint(0, date_range))
        if random.random() < month_weights[d.month - 1] / 3:
            return d
        return START_DATE + timedelta(days=random.randint(0, date_range))

    orders = []
    for i in range(1, N_ORDERS + 1):
        cust   = random.choice(cust_ids)
        prod   = random.choice(prod_ids)
        qty    = random.randint(1, 10)
        prod_row = products_df[products_df["product_id"] == prod].iloc[0]
        price    = prod_row["selling_price"]
        cost     = prod_row["cost_price"]
        discount = round(random.choice([0, 0, 0, 0.05, 0.10, 0.15, 0.20]), 2)
        status   = random.choices(
            ["Delivered", "Returned", "Cancelled", "Pending"],
            weights=STATUS_WEIGHTS
        )[0]
        order_date = weighted_date()

        orders.append({
            "order_id":       f"ORD{i:05d}",
            "customer_id":    cust,
            "product_id":     prod,
            "order_date":     order_date.strftime("%Y-%m-%d"),
            "quantity":       qty,
            "unit_price":     round(price, 2),
            "discount":       discount,
            "revenue":        round(price * qty * (1 - discount), 2),
            "cost":           round(cost * qty, 2),
            "profit":         round((price * (1 - discount) - cost) * qty, 2),
            "payment_method": random.choice(PAYMENT_METHODS),
            "status":         status,
            "ship_days":      random.randint(1, 10) if status == "Delivered" else None,
        })
    return pd.DataFrame(orders)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("Generating customers...")
    customers = generate_customers()
    customers.to_csv(f"{OUTPUT_DIR}/customers_raw.csv", index=False)
    print(f"  → {len(customers)} customers saved.")

    print("Generating products...")
    products = generate_products()
    products.to_csv(f"{OUTPUT_DIR}/products_raw.csv", index=False)
    print(f"  → {len(products)} products saved.")

    print("Generating orders...")
    orders = generate_orders(customers, products)
    orders.to_csv(f"{OUTPUT_DIR}/orders_raw.csv", index=False)
    print(f"  → {len(orders)} orders saved.")

    print("\nDone! Raw CSVs are in /data/")
