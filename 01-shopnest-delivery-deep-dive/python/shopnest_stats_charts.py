"""ShopNest delivery deep dive: reconciliation, statistics, promise-recalibration scenario, charts.
Run from the data folder: python ../python/shopnest_stats_charts.py
"""
import duckdb, pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

con = duckdb.connect()
sql = open("../sql/shopnest_delivery_deep_dive.sql").read()
setup = sql.split("-- Q1.")[0]           # load + model tables only
setup = "\n".join(l for l in setup.splitlines() if not l.strip().startswith("--"))
for stmt in setup.split(";"):
    if "CREATE" in stmt:
        con.execute(stmt)
d = con.execute("SELECT * FROM delivered").df()
o = con.execute("SELECT * FROM orders").df()

# 1. Reconcile with the Power BI report (timestamp comparison, all orders)
ts_late = ((o.delivered_at > o.promised_at) & o.delivered_at.notna()).sum()
date_late = ((o.delivered_at.dt.normalize() > o.promised_at.dt.normalize()) & o.delivered_at.notna()).sum()
same_day = ((o.delivered_at > o.promised_at) & (o.delivered_at.dt.normalize() == o.promised_at.dt.normalize())).sum()
print(f"Late by timestamp (dashboard rule): {ts_late:,} | late by calendar day: {date_late:,} | delivered on promise day after midnight: {same_day:,}")

# 2. Significance tests
ct = pd.crosstab(d.seller_missed_handover, d.is_late)
chi2, p, *_ = stats.chi2_contingency(ct)
rr = d[d.seller_missed_handover == 1].is_late.mean() / d[d.seller_missed_handover == 0].is_late.mean()
print(f"Handover miss -> late: chi2={chi2:.0f}, p={p:.1e}, relative risk {rr:.2f}x")
r = d.dropna(subset=["score"])
u = stats.mannwhitneyu(r[r.is_late == 1].score, r[r.is_late == 0].score)
print(f"Review score late {r[r.is_late==1].score.mean():.2f} vs on time {r[r.is_late==0].score.mean():.2f}, Mann-Whitney p={u.pvalue:.1e}")
dd = d.dropna(subset=["distance_km"])
lg = stats.pointbiserialr(dd.is_late, dd.distance_km)
print(f"Distance vs late: r={lg.statistic:.3f}, p={lg.pvalue:.1e}")

# 3. Late-order attribution: how much of the late pool sits on SP -> RJ
late_total = d.is_late.sum()
sprj = d[(d.seller_state == "SP") & (d.customer_state == "RJ")]
print(f"SP->RJ: {len(sprj):,} orders ({len(sprj)/len(d):.1%}), {sprj.is_late.sum():,} late = {sprj.is_late.sum()/late_total:.1%} of all late orders")

# 4. Promise recalibration scenario: promise = route-level 90th percentile of actual delivery days
#    (route = seller state -> customer state; routes under 30 orders keep their current promise)
train = d[d.purchased_at < "2018-01-01"]; test = d[d.purchased_at >= "2018-01-01"].copy()
p90 = train.groupby(["seller_state", "customer_state"]).total_days.agg(["count", lambda s: s.quantile(0.90)])
p90.columns = ["n", "p90"]
p90 = p90[p90.n >= 30].p90.apply(np.ceil)
test = test.join(p90, on=["seller_state", "customer_state"])
test["new_promise"] = test.p90.fillna(test.promised_days)
test["new_late"] = (test.total_days > test.new_promise).astype(int)
print(f"Scenario on 2018 orders (rule learned on 2017): promise {test.promised_days.mean():.1f} -> {test.new_promise.mean():.1f} days; "
      f"late rate {test.is_late.mean():.1%} -> {test.new_late.mean():.1%}")
sh = test[test.distance_km < 500]
print(f"  Routes under 500 km: promise {sh.promised_days.mean():.1f} -> {sh.new_promise.mean():.1f} days")

# Charts
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
st = d.groupby(np.where(d.is_late == 1, "Late", "On time"))[["approval_days", "seller_days", "carrier_days"]].mean().loc[["On time", "Late"]]
fig, ax = plt.subplots(figsize=(7.5, 3.6)); left = np.zeros(2)
for col, lab, c in zip(st.columns, ["Approval", "Seller handling", "Carrier transit"], ["#9aa5b1", "#e07a5f", "#2e86c1"]):
    ax.barh(st.index, st[col], left=left, label=lab, color=c); left += st[col].values
for i, v in enumerate(left): ax.text(v + 0.4, i, f"{v:.1f} days", va="center")
ax.set_xlabel("Average days from purchase to delivery"); ax.legend(frameon=False, loc="lower right")
ax.set_title("Late orders spend 20 extra days with the carrier", loc="left")
fig.tight_layout(); fig.savefig("../charts/sn_stage_split.png", dpi=160)

m = d[(d.purchased_at >= "2017-01-01") & (d.purchased_at < "2018-09-01")].groupby(d.purchased_at.dt.to_period("M"))
mm = pd.DataFrame({"late": m.is_late.mean() * 100, "promised": m.promised_days.mean(), "actual": m.total_days.mean()})
fig, ax1 = plt.subplots(figsize=(9, 4)); x = mm.index.strftime("%b %y")
ax1.bar(x, mm.late, color=["#c0392b" if v > 10 else "#9aa5b1" for v in mm.late]); ax1.set_ylabel("Late orders (%)")
ax1.tick_params(axis="x", rotation=60)
ax1.set_title("Late rate spikes after Black Friday 2017 and in Feb to Mar 2018", loc="left")
fig.tight_layout(); fig.savefig("../charts/sn_late_rate_by_month.png", dpi=160)

lab = ["On time", "1-3 days late", "4-7 days late", "8+ days late"]
band = pd.cut(r.days_vs_promise, [-999, 0, 3, 7, 999], labels=lab)
sc = r.groupby(band, observed=True).score.mean()
fig, ax = plt.subplots(figsize=(7, 3.8))
bars = ax.bar(sc.index.astype(str), sc.values, color=["#2e86c1", "#d4a373", "#e07a5f", "#c0392b"])
ax.bar_label(bars, fmt="%.2f"); ax.set_ylim(0, 5); ax.set_ylabel("Average review score (1-5)")
ax.set_title("Each extra day late costs review stars", loc="left")
fig.tight_layout(); fig.savefig("../charts/sn_reviews_by_lateness.png", dpi=160)

db = pd.cut(dd.distance_km, [0, 100, 500, 1000, 2000, 99999], labels=["<100", "100-500", "500-1,000", "1,000-2,000", "2,000+"], right=False)
lr = dd.groupby(db, observed=True).is_late.mean() * 100
fig, ax = plt.subplots(figsize=(7, 3.8))
bars = ax.bar(lr.index.astype(str), lr.values, color="#2e86c1"); ax.bar_label(bars, fmt="%.1f%%")
ax.set_xlabel("Seller to customer distance (km)"); ax.set_ylabel("Late orders (%)")
ax.set_title("Late rate nearly triples from local to cross-country", loc="left")
fig.tight_layout(); fig.savefig("../charts/sn_late_by_distance.png", dpi=160)
print("charts saved")

# 5. Alternative promise rules (learned on 2017, tested on 2018)
def scenario(q, peak_buffer=0):
    pq = train.groupby(["seller_state", "customer_state"]).total_days.agg(["count", lambda s: s.quantile(q)])
    pq.columns = ["n", "pq"]; pq = pq[pq.n >= 30].pq.apply(np.ceil)
    t = d[d.purchased_at >= "2018-01-01"].join(pq, on=["seller_state", "customer_state"])
    peak = t.purchased_at.dt.month.isin([11, 12, 1, 2, 3])
    t["np"] = t.pq.fillna(t.promised_days) + np.where(peak & t.pq.notna(), peak_buffer, 0)
    return t.promised_days.mean(), t.np.mean(), t.is_late.mean(), (t.total_days > t.np).mean()
for q, b in [(0.90, 0), (0.95, 0), (0.95, 5)]:
    cur_p, new_p, cur_l, new_l = scenario(q, b)
    print(f"Rule P{int(q*100)} + {b}d peak buffer: promise {cur_p:.1f} -> {new_p:.1f} days, late {cur_l:.1%} -> {new_l:.1%}")
