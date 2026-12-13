"""Project 3: significance tests and charts for payment failures and churn."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

t = pd.read_csv("paypal_transactions.csv", parse_dates=["timestamp"])
u = pd.read_csv("paypal_users.csv")
f = t.groupby("user_id").agg(fails=("status", lambda s: (s == "Failed").sum())).reset_index()
d = f.merge(u[["user_id", "is_churned"]], on="user_id")
d["cohort"] = np.where(d.fails >= 2, "2+ failures", "0-1 failures")

# Chi-square: churn vs cohort
ct = pd.crosstab(d.cohort, d.is_churned)
chi2, p, _, _ = stats.chi2_contingency(ct)
r = d.groupby("cohort").is_churned.agg(["mean", "count", "sum"])
def wilson(k, n, z=1.96):
    ph = k / n; den = 1 + z**2 / n
    c = (ph + z**2 / (2 * n)) / den; h = z * np.sqrt(ph * (1 - ph) / n + z**2 / (4 * n**2)) / den
    return c - h, c + h
print("Churn by cohort:\n", r)
for c, row in r.iterrows():
    lo, hi = wilson(row["sum"], row["count"]); print(f"  {c}: 95% CI {lo:.1%} to {hi:.1%}")
rr = r.loc["2+ failures", "mean"] / r.loc["0-1 failures", "mean"]
print(f"Chi-square={chi2:.1f}, p={p:.2e}, relative risk={rr:.2f}x")

# High-value test (Fisher, small sample)
t["hv"] = t.amount_usd > 800
ct2 = pd.crosstab(t.hv, t.status == "Failed")
print("High-value Fisher p =", round(stats.fisher_exact(ct2)[1], 3), "| n above $800 =", int(t.hv.sum()))

# International vs domestic
ct3 = pd.crosstab(t.txn_type == "International", t.status == "Failed")
print("International vs rest chi2 p =", f"{stats.chi2_contingency(ct3)[1]:.2e}")

# Annualise fixable losses
days = (t.timestamp.max() - t.timestamp.min()).days
fx = t[(t.status == "Failed") & t.failure_reason.isin(["Gateway Timeout", "False Fraud Flag"])]
lost = (fx.amount_usd * np.where(fx.txn_type == "International", 0.044, 0.029)).sum()
print(f"Window {days} days, fixable lost fee ${lost:,.0f}, annualised ${lost*365/days:,.0f}")

# Charts
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(7, 4))
coh = d.assign(c=pd.cut(d.fails, [-1, 0, 1, 99], labels=["0 failures", "1 failure", "2+ failures"])).groupby("c", observed=True).is_churned.mean() * 100
bars = ax.bar(coh.index, coh.values, color=["#9aa5b1", "#9aa5b1", "#c0392b"])
ax.bar_label(bars, fmt="%.1f%%"); ax.set_ylabel("Churn rate (%)"); ax.set_title("Users with 2+ failures churn at about 4x the rate", loc="left")
fig.tight_layout(); fig.savefig("charts/p3_churn_by_failures.png", dpi=160)

fig, ax = plt.subplots(figsize=(7, 4))
fr = t[t.status == "Failed"].failure_reason.value_counts().sort_values()
col = ["#2e86c1" if x in ("Gateway Timeout", "False Fraud Flag") else "#9aa5b1" for x in fr.index]
bars = ax.barh(fr.index, fr.values, color=col); ax.bar_label(bars)
ax.set_xlabel("Failed transactions"); ax.set_title("37% of failures are fixable in-house (blue)", loc="left")
fig.tight_layout(); fig.savefig("charts/p3_failure_reasons.png", dpi=160)
