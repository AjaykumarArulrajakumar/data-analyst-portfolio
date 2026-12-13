"""Project 1: hypothesis test on rider rating, distance correlation, charts."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

r = pd.read_csv("food_delivery_real.csv")
R = 6371
la1, lo1, la2, lo2 = map(np.radians, [r.Restaurant_latitude, r.Restaurant_longitude, r.Delivery_location_latitude, r.Delivery_location_longitude])
a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
r["km"] = 2 * R * np.arcsin(np.sqrt(a))
r = r[(r.km <= 30) & (r.Delivery_person_Ratings <= 5)]
t = r["Time_taken(min)"]
low, high = t[r.Delivery_person_Ratings < 4.5], t[r.Delivery_person_Ratings >= 4.5]
w = stats.ttest_ind(low, high, equal_var=False)
d = (low.mean() - high.mean()) / np.sqrt((low.var() + high.var()) / 2)
print(f"Rating <4.5: n={len(low)}, mean {low.mean():.1f}; >=4.5: n={len(high)}, mean {high.mean():.1f}")
print(f"Welch t={w.statistic:.1f}, p={w.pvalue:.1e}, Cohen's d={d:.2f}")
c = stats.pearsonr(r.km, t); print(f"Distance vs time r={c.statistic:.2f}, p={c.pvalue:.1e}")
ca = stats.pearsonr(r.Delivery_person_Age, t); print(f"Rider age vs time r={ca.statistic:.2f}")

o = pd.read_csv("dominos_delivery_orders.csv")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
st = o.groupby(np.where(o.is_late == 1, "Late", "On time"))[["prep_time_mins", "dispatch_wait_mins", "road_time_mins"]].mean().loc[["On time", "Late"]]
fig, ax = plt.subplots(figsize=(7, 3.6)); left = np.zeros(2)
for col, lab, clr in zip(st.columns, ["Prep", "Dispatch wait", "Road"], ["#9aa5b1", "#e07a5f", "#2e86c1"]):
    ax.barh(st.index, st[col], left=left, label=lab, color=clr); left += st[col].values
ax.axvline(30, ls="--", color="black", lw=1); ax.text(30.5, 1.35, "30-min promise", fontsize=9)
ax.set_xlabel("Average minutes"); ax.legend(frameon=False, loc="lower right")
ax.set_title("Late orders lose most time on the road and waiting for a rider", loc="left")
fig.tight_layout(); fig.savefig("charts/p1_stage_decomposition.png", dpi=160)

bands = pd.cut(o.distance_km, [0, 2, 4, 6, 8, 99], labels=["<2", "2-4", "4-6", "6-8", "8+"], right=False)
lr = o.groupby(bands, observed=True).is_late.mean() * 100
fig, ax = plt.subplots(figsize=(7, 3.8))
bars = ax.bar(lr.index.astype(str), lr.values, color=["#9aa5b1", "#9aa5b1", "#c0392b", "#c0392b", "#c0392b"])
ax.bar_label(bars, fmt="%.0f%%"); ax.set_xlabel("Delivery distance (km)"); ax.set_ylabel("Late orders (%)")
ax.set_title("Beyond 4 km, most orders miss the 30-minute promise", loc="left")
fig.tight_layout(); fig.savefig("charts/p1_late_by_distance.png", dpi=160)
