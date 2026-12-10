"""Generates a larger SYNTHETIC jewellery-business data set (not real company data) for trying DocBrain on bulk files.

Writes bulk_data/:
  sales_transactions_2026.csv   ~60,000 sales lines (1 Jan - 10 Dec 2026), about 7 MB
  inventory_full.xlsx           250 SKUs (sheet Stock) + suppliers (sheet Suppliers)
  customers_2026.csv            6,000 fake customers (example.com emails)
  sales_2026_summary.md         totals by month / city / product / channel computed from the lines above, so questions about totals
                                can be answered exactly (a model only sees a few rows at a time, it cannot add up 60,000 lines itself)
Run: python make_bulk_data.py
"""
import csv
import datetime as dt
import os
import random
from collections import defaultdict

import openpyxl

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bulk_data")
random.seed(2026)
CITIES = {"Surat": 0.30, "Mumbai": 0.22, "Delhi": 0.16, "Ahmedabad": 0.10, "Bengaluru": 0.08, "Hyderabad": 0.07, "Kolkata": 0.07}
# product: (category, unit price in INR, seasonal peak month)
PRODUCTS = {"Diamond ring": ("Rings", 30000, 11), "Solitaire pendant": ("Pendants", 42000, 2), "Gold chain": ("Chains", 15000, 10), "Emerald pendant": ("Pendants", 24000, 5),
            "Ruby bracelet": ("Bracelets", 25000, 3), "Diamond earrings": ("Earrings", 36000, 11), "Gold bangle": ("Bangles", 52000, 10), "Mangalsutra": ("Necklaces", 48000, 4),
            "Pearl necklace": ("Necklaces", 33000, 6), "Platinum band": ("Rings", 38000, 2)}
CHANNELS = {"Showroom": 0.5, "Online": 0.3, "Wholesale": 0.2}
CUSTOMER_TYPES = {"Showroom": {"Retail customer": 0.85, "Corporate gifting": 0.15}, "Online": {"Retail customer": 0.95, "Corporate gifting": 0.05}, "Wholesale": {"Jeweller": 0.6, "Wholesaler": 0.3, "Corporate gifting": 0.1}}
SALESPEOPLE = ["Aarav Shah", "Isha Mehta", "Rohan Desai", "Priya Nair", "Kabir Singh", "Meera Joshi", "Vikram Patel", "Ananya Rao", "Dev Malhotra", "Sana Khan", "Nikhil Gupta", "Pooja Iyer", "Yash Kapoor", "Tara Bose", "Harsh Vora", "Neha Kulkarni"]
PAYMENTS = {"UPI": 0.30, "Card": 0.28, "Bank transfer": 0.22, "Cash": 0.10, "EMI": 0.10}
N_CUSTOMERS = 6000


def pick(d):
    return random.choices(list(d), weights=list(d.values()))[0]


def build_sales():
    rows, day, end = [], dt.date(2026, 1, 1), dt.date(2026, 12, 10)
    n = 0
    while day <= end:
        for _ in range(random.choices([100, 150, 200, 260], weights=[3, 4, 3, 1])[0]):  # ~55,000 lines, about 8 MB
            name = random.choices(list(PRODUCTS), weights=[1 + 1.4 * (1 if abs(day.month - PRODUCTS[p][2]) <= 1 else 0) for p in PRODUCTS])[0]
            cat, price, _peak = PRODUCTS[name]
            ch = pick(CHANNELS)
            units = random.choices([1, 2, 3, 5, 10], weights=[60, 20, 8, 7, 5])[0] if ch == "Wholesale" else random.choices([1, 2], weights=[85, 15])[0]
            disc = {"Showroom": 0.0, "Online": 0.05, "Wholesale": 0.12}[ch]
            gross = units * price * random.uniform(0.92, 1.08)
            rev = round(gross * (1 - disc), -1)
            cost = round(units * price * random.uniform(0.62, 0.78), -1)
            n += 1
            rows.append([f"INV-2026-{n:05d}", day.isoformat(), pick(CITIES), name, cat, ch, units, int(rev), f"C-{random.randint(1, N_CUSTOMERS):05d}", pick(CUSTOMER_TYPES[ch]),
                         random.choice(SALESPEOPLE), pick(PAYMENTS), int(disc * 100), int(cost), round((rev - cost) / rev * 100, 1) if rev else 0])
        day += dt.timedelta(days=1)
    return rows


def build_inventory():
    sup = {"Shree Gems": "Surat", "Navkar Diamonds": "Surat", "Golden Arc": "Mumbai", "Pearl House": "Hyderabad", "Royal Metals": "Jaipur", "Emerald Hub": "Jaipur"}
    rows = []
    for i in range(250):
        name = random.choice(list(PRODUCTS)); cat, price, _ = PRODUCTS[name]
        carat = round(random.uniform(0.2, 2.5), 2) if "iamond" in name or "olitaire" in name else ""
        reorder = random.choice([5, 8, 10, 15])
        stock = max(0, int(random.gauss(reorder * 1.6, reorder * 0.9)))
        rows.append([f"SKU-{1000 + i}", name, cat, carat, stock, reorder, price, random.choice(list(sup)), "LOW" if stock <= reorder else "OK"])
    return rows, sup


def main():
    os.makedirs(OUT, exist_ok=True)
    sales = build_sales()
    with open(os.path.join(OUT, "sales_transactions_2026.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["invoice", "date", "city", "product", "category", "channel", "units", "revenue_inr", "customer_id", "customer_type", "salesperson", "payment_method", "discount_pct", "cost_inr", "margin_pct"]); w.writerows(sales)
    first = {}
    for r in sales: first.setdefault(r[8], r[1])
    with open(os.path.join(OUT, "customers_2026.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["customer_id", "name", "city", "type", "first_purchase", "loyalty_tier", "email"])
        fn = ["Aarav", "Vivaan", "Aditya", "Diya", "Anaya", "Isha", "Rohan", "Kabir", "Meera", "Sana", "Neha", "Pooja", "Yash", "Tara", "Harsh", "Riya", "Arjun", "Kavya", "Ishaan", "Zoya"]
        ln = ["Shah", "Mehta", "Desai", "Patel", "Nair", "Singh", "Joshi", "Rao", "Kapoor", "Khan", "Gupta", "Iyer", "Bose", "Vora", "Kulkarni", "Sharma", "Jain", "Reddy"]
        for i in range(1, N_CUSTOMERS + 1):
            cid = f"C-{i:05d}"; a, b = random.choice(fn), random.choice(ln)
            w.writerow([cid, f"{a} {b}", pick(CITIES), random.choices(["Retail customer", "Jeweller", "Wholesaler", "Corporate gifting"], weights=[70, 14, 8, 8])[0],
                        first.get(cid, ""), random.choices(["Bronze", "Silver", "Gold", "Platinum"], weights=[50, 28, 16, 6])[0], f"{a.lower()}.{b.lower()}{i}@example.com"])
    inv, sup = build_inventory()
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Stock"
    ws.append(["sku", "item", "category", "carat", "in_stock", "reorder_level", "unit_price_inr", "supplier", "status"])
    for r in inv: ws.append(r)
    s2 = wb.create_sheet("Suppliers"); s2.append(["supplier", "city"])
    for k, v in sup.items(): s2.append([k, v])
    wb.save(os.path.join(OUT, "inventory_full.xlsx"))

    def agg(idx):
        d = defaultdict(lambda: [0, 0, 0])
        for r in sales:
            a = d[r[idx]]; a[0] += 1; a[1] += r[6]; a[2] += r[7]
        return d
    total = sum(r[7] for r in sales); units = sum(r[6] for r in sales)
    tbl = lambda title, d, key=lambda kv: -kv[1][2]: f"## {title}\n\n| {title.split(' ')[-1].title()} | Sales lines | Units | Revenue (INR) | Share |\n|---|---:|---:|---:|---:|\n" + "\n".join(
        f"| {k} | {v[0]:,} | {v[1]:,} | {v[2]:,} | {v[2] / total:.1%} |" for k, v in sorted(d.items(), key=key)) + "\n"
    months = agg(1)
    by_month = defaultdict(lambda: [0, 0, 0])
    for r in sales:
        m = by_month[r[1][:7]]; m[0] += 1; m[1] += r[6]; m[2] += r[7]
    low = [r for r in inv if r[8] == "LOW"]
    md = ["# Sales 2026 - summary (synthetic sample data)", "",
          "Computed from `sales_transactions_2026.csv` (1 Jan - 10 Dec 2026). This is generated sample data, not real company data.", "",
          f"- **Total revenue:** INR {total:,} (about INR {total / 1e7:.2f} crore)", f"- **Units sold:** {units:,}", f"- **Sales lines (invoices):** {len(sales):,}",
          f"- **Average line value:** INR {total // len(sales):,}", ""]
    md.append("## Revenue by month\n\n| Month | Sales lines | Units | Revenue (INR) |\n|---|---:|---:|---:|\n" + "\n".join(f"| {k} | {v[0]:,} | {v[1]:,} | {v[2]:,} |" for k, v in sorted(by_month.items())) + "\n")
    md += [tbl("Revenue by city", agg(2)), tbl("Revenue by product", agg(3)), tbl("Revenue by category", agg(4)), tbl("Revenue by channel", agg(5)),
           tbl("Revenue by customer type", agg(9)), tbl("Revenue by payment method", agg(11)), tbl("Revenue by salesperson", agg(10))]
    cost_total = sum(r[13] for r in sales)
    md.append(f"## Profitability\n\n- Total cost of goods: INR {cost_total:,}; gross profit INR {total - cost_total:,}; **gross margin {(total - cost_total) / total:.1%}**.\n- Customers with at least one purchase: {len({r[8] for r in sales}):,} of {N_CUSTOMERS:,} on the customer list.\n")
    q = defaultdict(int)
    for r in sales: q["Q" + str((int(r[1][5:7]) - 1) // 3 + 1)] += r[7]
    md.append("## Revenue by quarter\n\n| Quarter | Revenue (INR) |\n|---|---:|\n" + "\n".join(f"| {k} | {v:,} |" for k, v in sorted(q.items())) + "\n")
    best = max(by_month.items(), key=lambda kv: kv[1][2])
    md.append(f"## Highlights\n\n- Best month: **{best[0]}** with INR {best[1][2]:,}.\n- Top city: **{max(agg(2).items(), key=lambda kv: kv[1][2])[0]}**. Top product: **{max(agg(3).items(), key=lambda kv: kv[1][2])[0]}**.\n")
    md.append(f"## Inventory snapshot (`inventory_full.xlsx`)\n\n- SKUs: {len(inv)}; units in stock: {sum(r[4] for r in inv):,}; SKUs at or below reorder level: {len(low)}.\n"
              "- Lowest stock lines: " + ", ".join(f"{r[0]} {r[1]} ({r[4]} left)" for r in sorted(low, key=lambda r: r[4])[:5]) + "\n")
    with open(os.path.join(OUT, "sales_2026_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"{len(sales)} sales lines, {len(inv)} SKUs, total INR {total:,}")


if __name__ == "__main__":
    main()
