"""Project 2: propagation regression, buffer analysis and charts (real BTS NYC 2013 data)."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

f = pd.read_csv("flights_nyc2013.csv", na_values="NA")
f = f.dropna(subset=["tailnum", "dep_delay"]).copy()
f = f.sort_values(["tailnum", "year", "month", "day", "sched_dep_time"])
g = f.groupby(["tailnum", "year", "month", "day"])
f["prev_arr_delay"] = g.arr_delay.shift()
f["prev_sched_arr"] = g.sched_arr_time.shift()
def mins(hhmm): return (hhmm // 100) * 60 + hhmm % 100
# scheduled ground buffer: next scheduled departure minus previous scheduled arrival (same day, minutes)
f["buffer"] = mins(f.sched_dep_time) - mins(f.prev_sched_arr)
p = f.dropna(subset=["prev_arr_delay"]).copy()
p = p[(p.buffer > 0) & (p.buffer < 24 * 60)]

# OLS: dep_delay ~ prev_arr_delay + hour (control for time of day)
X = np.column_stack([np.ones(len(p)), p.prev_arr_delay, p.hour])
beta, *_ = np.linalg.lstsq(X, p.dep_delay, rcond=None)
print(f"Pairs used: {len(p):,}")
print(f"OLS controlling for hour: each 1 min of previous arrival delay adds {beta[1]:.2f} min to next departure")
slope_simple = stats.linregress(p.prev_arr_delay, p.dep_delay)
print(f"Simple slope {slope_simple.slope:.2f}, r={slope_simple.rvalue:.3f}, p={slope_simple.pvalue:.1e}")

# Buffer analysis: among flights whose previous leg was 15+ min late, does buffer absorb it?
late = p[p.prev_arr_delay >= 15].copy()
late["buffer_band"] = pd.cut(late.buffer, [0, 60, 120, 240, 1440], labels=["<1h", "1-2h", "2-4h", "4h+"])
bb = late.groupby("buffer_band", observed=True).agg(flights=("dep_delay", "size"),
        avg_dep_delay=("dep_delay", "mean"), pct_delayed=("dep_delay", lambda s: (s >= 15).mean() * 100)).round(1)
print("\nPrevious leg 15+ min late, by scheduled buffer:\n", bb)
print(f"\nMedian buffer in data: {p.buffer.median():.0f} min (aircraft leave NYC and return; turnarounds happen elsewhere)")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
h = f.groupby("hour").dep_delay.apply(lambda s: (s >= 15).mean() * 100)
h = h[(h.index >= 5) & (h.index <= 23)]
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(h.index, h.values, marker="o", color="#c0392b")
ax.set_xlabel("Scheduled departure hour"); ax.set_ylabel("Flights delayed 15+ min (%)")
ax.set_title("Delays build through the day: 6% at 5am to 38% at 9pm", loc="left"); ax.set_xticks(range(5, 24, 2))
fig.tight_layout(); fig.savefig("charts/p2_cascade_by_hour.png", dpi=160)

fig, ax = plt.subplots(figsize=(7, 4))
lab = ["On time", "1-14 min", "15-59 min", "60+ min"]
v = pd.cut(p.prev_arr_delay, [-999, 0, 14, 59, 9999], labels=lab)
s = p.groupby(v, observed=True).dep_delay.apply(lambda x: (x >= 15).mean() * 100)
bars = ax.bar(s.index.astype(str), s.values, color=["#9aa5b1", "#d4a373", "#e07a5f", "#c0392b"])
ax.bar_label(bars, fmt="%.0f%%"); ax.set_xlabel("Previous leg arrival delay"); ax.set_ylabel("Next departure delayed 15+ min (%)")
ax.set_title("A late inbound aircraft makes the next flight late", loc="left")
fig.tight_layout(); fig.savefig("charts/p2_propagation.png", dpi=160)
