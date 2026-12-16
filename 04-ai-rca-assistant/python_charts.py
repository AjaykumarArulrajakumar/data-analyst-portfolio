"""Charts for the RCA assistant case study, drawn from the n8n run log."""
import csv, json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from datetime import date
facts = json.load(open("data/weekly_facts.json"))
log = {r["week"]: r for r in csv.DictReader(open("results/rca_run_log.csv", encoding="utf-8-sig"))}
BLUE, RED, GREY = "#2b83c6", "#c0392b", "#95a5a6"
COL = {"closure": "#7f8c8d", "calendar": "#7f8c8d", "reversal": RED, "guest": "#d68910", "customer": "#8e44ad",
       "new_customers": "#16a085", "volume_up": BLUE, "volume_down": BLUE, "aov": BLUE}
LABEL = {"closure": "Closure or bank holiday", "calendar": "Closure or bank holiday", "reversal": "Order placed then cancelled",
         "guest": "Guest checkouts", "customer": "One customer", "new_customers": "First-time customers",
         "volume_up": "Order volume or basket size", "volume_down": "Order volume or basket size", "aov": "Order volume or basket size"}
wk = [date.fromisoformat(f["week"]) for f in facts]
rev = [f["revenue"] / 1000 for f in facts]
fig, ax = plt.subplots(figsize=(10, 4.6))
ax.plot(wk, rev, color=GREY, lw=1.6, zorder=1)
seen = set()
for f in facts:
    r = log.get(f["week"])
    if r and r["flagged"].lower() == "true":
        c = r["lead_cause"]; lab = LABEL[c]
        ax.scatter(date.fromisoformat(f["week"]), f["revenue"] / 1000, s=70, color=COL[c], zorder=3,
                   label=None if lab in seen else lab, edgecolor="white", lw=1)
        seen.add(lab)
for wkey, txt, dy in [("2011-01-17", "74,215 jars ordered\nand cancelled", 40), ("2011-04-25", "Easter and royal\nwedding holidays", -55),
                      ("2011-12-05", "80,995 units ordered\nand cancelled", -20), ("2011-09-19", "one customer:\nGBP 71.6K", 30)]:
    f = next(x for x in facts if x["week"] == wkey)
    ax.annotate(txt, (date.fromisoformat(wkey), f["revenue"] / 1000), xytext=(0, dy), textcoords="offset points",
                ha="center", fontsize=8.5, color="#333", arrowprops=dict(arrowstyle="-", color="#999", lw=0.8))
ax.set_title("16 of 49 weeks flagged; 12 traced to a specific cause", loc="left", fontsize=12)
ax.set_ylabel("Weekly revenue (GBP thousands)")
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, fontsize=8.5, loc="upper left")
fig.tight_layout(); fig.savefig("results/rca_timeline.png", dpi=160); plt.close()
