"""Project 5: consolidation scenario, SCMS mode test and charts."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

s = pd.read_csv("supplychain_supplier_shipments.csv")
g = s.groupby("supplier_id").agg(n=("shipment_id","size"), qty=("order_qty","sum"), defects=("defective_units","sum"),
        delay=("delay_days","sum"), otd=("on_time_flag","mean"))
g["def_rate"] = g.defects / g.qty; g["delay_per_ship"] = g.delay / g.n
bottom = ["SUP-01","SUP-25","SUP-05","SUP-06","SUP-24"]; top = ["SUP-18","SUP-16","SUP-11","SUP-19","SUP-17"]
b, t = g.loc[bottom], g.loc[top]
t_def = t.defects.sum()/t.qty.sum(); t_delay = t.delay.sum()/t.n.sum()
def_avoided = b.defects.sum() - b.qty.sum()*t_def
delay_avoided = b.delay.sum() - b.n.sum()*t_delay
print(f"Bottom 5: {int(b.n.sum())} shipments, defects {int(b.defects.sum()):,}, delay days {int(b.delay.sum()):,}")
print(f"If moved to top-5 performance: defects avoided {def_avoided:,.0f} ({def_avoided/b.defects.sum():.0%}), delay days avoided {delay_avoided:,.0f} ({delay_avoided/b.delay.sum():.0%})")

r = pd.read_csv("scms_pharma_shipments.csv", dtype=str)
r = r[r["Shipment Mode"].notna()]
sd = pd.to_datetime(r["Scheduled Delivery Date"], format="%d-%m-%Y"); dd = pd.to_datetime(r["Delivered to Client Date"], format="%d-%m-%Y")
r["on_time"] = dd <= sd
ct = pd.crosstab(r["Shipment Mode"].isin(["Air","Air Charter"]), r.on_time)
print("Air vs surface on-time chi2 p =", f"{stats.chi2_contingency(ct)[1]:.1e}")
rdc = r["Vendor"].eq("SCMS from RDC")
print(f"RDC share of shipments {rdc.mean():.0%}; on-time RDC {r[rdc].on_time.mean():.1%} vs others {r[~rdc].on_time.mean():.1%}")

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.spines.top":False,"axes.spines.right":False})
fr = r.assign(f=pd.to_numeric(r["Freight Cost (USD)"],errors="coerce"), w=pd.to_numeric(r["Weight (Kilograms)"],errors="coerce"))
fr = fr.assign(v=pd.to_numeric(r["Line Item Value"],errors="coerce")); fr = fr[(fr.f>0)&(fr.w>0)&(fr.v>0)]
m = fr.groupby("Shipment Mode").apply(lambda x: (x.f/x.w).median(), include_groups=False).reindex(["Ocean","Truck","Air Charter","Air"])
ot = r.groupby("Shipment Mode").on_time.mean().reindex(m.index)*100
fig, ax = plt.subplots(figsize=(7,4))
bars = ax.bar(m.index, m.values, color="#2e86c1"); ax.bar_label(bars, labels=[f"${v:.2f}/kg\n{o:.0f}% on time" for v,o in zip(m.values, ot.values)])
ax.set_ylabel("Median freight cost (USD per kg)"); ax.set_ylim(0, m.max()*1.35)
ax.set_title("Air costs about 6x ocean per kg for 8 points more on-time", loc="left")
fig.tight_layout(); fig.savefig("charts/p5_mode_cost_vs_ontime.png", dpi=160)

sc = g.sort_values("otd")
fig, ax = plt.subplots(figsize=(7,4.5))
ax.scatter(g.otd*100, g.def_rate*100, s=40, color="#9aa5b1")
for sid in ["SUP-01","SUP-25","SUP-03","SUP-07","SUP-18","SUP-16"]:
    ax.annotate(sid, (g.loc[sid,"otd"]*100, g.loc[sid,"def_rate"]*100), xytext=(4,4), textcoords="offset points", fontsize=9)
ax.set_xlabel("On-time delivery (%)"); ax.set_ylabel("Defect rate (%)")
ax.set_title("Supplier scorecard: bottom-right is best", loc="left")
fig.tight_layout(); fig.savefig("charts/p5_supplier_scatter.png", dpi=160)
