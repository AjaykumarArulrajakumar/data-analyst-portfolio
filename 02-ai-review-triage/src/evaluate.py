"""Score a model's triage against facts it never saw: the customer's own star rating and the order's real delivery outcome.
Usage: python src/evaluate.py baseline        (or: claude_sample)"""
import sys, os, json
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
name = sys.argv[1] if len(sys.argv) > 1 else "baseline"
r = pd.read_csv(f"{ROOT}/outputs/triage_{name}.csv")
t = r[r.status != "skipped"].copy()
t = t[t.ai_sentiment.notna()]
m = {}
m["reviews_total"] = int(len(r)); m["reviews_with_text"] = int((r.status != "skipped").sum())
m["auto_routed_pct"] = round(100 * (r.status == "routed").sum() / m["reviews_with_text"], 1)
m["sent_to_human_pct"] = round(100 * (r.status == "needs_human").sum() / m["reviews_with_text"], 1)

# 1. Sentiment vs the customer's own stars (1-2 negative, 3 neutral, 4-5 positive)
truth = np.select([t.score <= 2, t.score == 3], ["negative", "neutral"], "positive")
t["truth"] = truth
m["sentiment_accuracy_pct"] = round(100 * (t.ai_sentiment == t.truth).mean(), 1)
labels = ["negative", "neutral", "positive"]
cm = pd.crosstab(pd.Categorical(t.truth, labels), pd.Categorical(t.ai_sentiment, labels), rownames=["stars say"], colnames=["model says"])
f1 = []
for lab in labels:
    tp = ((t.truth == lab) & (t.ai_sentiment == lab)).sum(); fp = ((t.truth != lab) & (t.ai_sentiment == lab)).sum(); fn = ((t.truth == lab) & (t.ai_sentiment != lab)).sum()
    p = tp / (tp + fp) if tp + fp else 0; rc = tp / (tp + fn) if tp + fn else 0
    f1.append(2 * p * rc / (p + rc) if p + rc else 0)
    m[f"recall_{lab}_pct"] = round(100 * rc, 1)
m["sentiment_macro_f1"] = round(float(np.mean(f1)), 3)
m["negative_reviews_caught_pct"] = m["recall_negative_pct"]

# 2. Delivery complaints vs the real delivery record
bad = (t.is_late == 1) | t.is_late.isna()      # late, or never delivered
tagged = t.ai_topic == "delivery_delay"
m["delivery_tag_precision_pct"] = round(100 * (bad & tagged).sum() / tagged.sum(), 1)   # tagged delay that really was late/undelivered
m["delivery_tag_recall_pct"] = round(100 * (bad & tagged).sum() / bad.sum(), 1)          # late/undelivered orders caught
m["late_orders_with_other_complaint"] = int(((t.is_late == 1) & ~tagged).sum())
m["delay_claims_on_on_time_orders"] = int(t["flags"].fillna("").str.contains("delay_claim_but_order_on_time").sum())

topics = t.groupby("ai_topic").agg(reviews=("review_id", "size"), avg_stars=("score", "mean"),
                                   late_or_undelivered_pct=("is_late", lambda s: 100 * ((s == 1) | s.isna()).mean())).round(2)
topics["share_pct"] = (100 * topics.reviews / topics.reviews.sum()).round(1)
json.dump(m, open(f"{ROOT}/outputs/metrics_{name}.json", "w"), indent=1)
topics.sort_values("reviews", ascending=False).to_csv(f"{ROOT}/outputs/topics_{name}.csv")
cm.to_csv(f"{ROOT}/outputs/confusion_{name}.csv")
print(json.dumps(m, indent=1)); print(topics.sort_values("reviews", ascending=False)); print(cm)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
tp_ = topics.sort_values("reviews")
fig, ax = plt.subplots(figsize=(7.5, 4))
bars = ax.barh(tp_.index.str.replace("_", " "), tp_.reviews, color=["#c0392b" if s < 3 else "#2e86c1" for s in tp_.avg_stars])
ax.bar_label(bars, labels=[f"{n:,}  ({s:.1f} stars)" for n, s in zip(tp_.reviews, tp_.avg_stars)], padding=3, fontsize=9)
ax.set_xlabel("Reviews"); ax.set_xlim(0, tp_.reviews.max() * 1.35)
ax.set_title(f"What customers write about ({name}); red = average under 3 stars", loc="left", fontsize=11)
fig.tight_layout(); fig.savefig(f"{ROOT}/outputs/topics_{name}.png", dpi=160)

fig, ax = plt.subplots(figsize=(5, 4))
pct = cm.div(cm.sum(axis=1), axis=0) * 100
ax.imshow(pct.values, cmap="Blues", vmin=0, vmax=100)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{pct.values[i, j]:.0f}%", ha="center", va="center", color="white" if pct.values[i, j] > 60 else "black")
ax.set_xticks(range(3), labels); ax.set_yticks(range(3), labels)
ax.set_xlabel("Model says"); ax.set_ylabel("Customer's stars say")
ax.set_title(f"Sentiment vs star rating ({name})", loc="left", fontsize=11)
fig.tight_layout(); fig.savefig(f"{ROOT}/outputs/confusion_{name}.png", dpi=160)
