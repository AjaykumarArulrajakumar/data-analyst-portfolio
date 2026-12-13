"""Project 4: ABC Pareto and monthly seasonality charts from the cleaned UCI retail data."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

r = pd.read_csv("online_retail_uci.csv", dtype=str, encoding="latin1")
r["qty"] = pd.to_numeric(r.Quantity); r["price"] = pd.to_numeric(r.UnitPrice)
excl = {"POST", "DOT", "M", "BANK CHARGES", "AMAZONFEE", "CRUK", "D", "S", "B", "PADS", "C2"}
s = r[~r.InvoiceNo.str.startswith("C") & (r.qty > 0) & (r.price > 0) & ~r.StockCode.isin(excl)].copy()
s["rev"] = s.qty * s.price
s["ts"] = pd.to_datetime(s.InvoiceDate, format="%m/%d/%Y %H:%M")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
sku = s.groupby("StockCode").rev.sum().sort_values(ascending=False)
cum = sku.cumsum() / sku.sum() * 100
x = np.arange(1, len(cum) + 1) / len(cum) * 100
fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(x, cum.values, color="#2e86c1")
ax.axhline(80, ls="--", color="#9aa5b1"); ax.axvline(21.1, ls="--", color="#9aa5b1")
ax.set_xlabel("% of SKUs (ranked by revenue)"); ax.set_ylabel("Cumulative % of revenue")
ax.set_title("21% of SKUs (class A) earn 80% of revenue", loc="left")
fig.tight_layout(); fig.savefig("charts/p4_abc_pareto.png", dpi=160)

m = s[s.ts < "2011-12-01"].groupby(s.ts.dt.to_period("M")).rev.sum() / 1000
fig, ax = plt.subplots(figsize=(8, 4))
ax.bar(m.index.strftime("%b %y"), m.values, color=["#c0392b" if v > 1000 else "#9aa5b1" for v in m.values])
ax.set_ylabel("Revenue (GBP thousands)"); ax.tick_params(axis="x", rotation=45)
ax.set_title("Revenue nearly triples from February to November", loc="left")
fig.tight_layout(); fig.savefig("charts/p4_monthly_revenue.png", dpi=160)
print("charts done", round(m.max() / m.min(), 2))
