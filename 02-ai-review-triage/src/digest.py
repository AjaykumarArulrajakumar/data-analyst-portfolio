"""Weekly digest: what changed in the last 7 days of triaged reviews, as Markdown (ready for email or Slack).
Usage: python src/digest.py baseline"""
import sys, os
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
name = sys.argv[1] if len(sys.argv) > 1 else "baseline"
r = pd.read_csv(f"{ROOT}/outputs/triage_{name}.csv")
r["created_at"] = pd.to_datetime(r.created_at, format="mixed")
end = r.created_at.max().normalize() + pd.Timedelta(days=1)
wk, prev = r[r.created_at >= end - pd.Timedelta(days=7)], r[(r.created_at >= end - pd.Timedelta(days=14)) & (r.created_at < end - pd.Timedelta(days=7))]
def topic_counts(d): return d[d.status != "skipped"].ai_topic.value_counts()
cur, old = topic_counts(wk), topic_counts(prev)
lines = [f"# Review triage digest: week ending {(end - pd.Timedelta(days=1)).date()}", "",
         f"- Reviews received: {len(wk):,} ({len(wk) - len(prev):+,} vs previous week); {int((wk.status != 'skipped').sum()):,} with text",
         f"- Auto-routed: {int((wk.status == 'routed').sum()):,}; sent to a person: {int((wk.status == 'needs_human').sum()):,}",
         f"- Average stars: {wk.score.mean():.2f} (previous week {prev.score.mean():.2f})", "",
         "## Complaints by topic", "", "| Topic | This week | Previous week | Change |", "| --- | --- | --- | --- |"]
for tp in cur.index:
    lines.append(f"| {tp.replace('_', ' ')} | {cur[tp]:,} | {int(old.get(tp, 0)):,} | {cur[tp] - int(old.get(tp, 0)):+,} |")
dl = wk[(wk.ai_topic == "delivery_delay")]
lines += ["", "## Delivery", "",
          f"- Delivery complaints: {len(dl):,}; {int((dl.is_late == 1).sum()):,} on orders that really were late, "
          f"{int(dl['flags'].fillna('').str.contains('delay_claim_but_order_on_time').sum()):,} on orders the records show as on time (check the carrier scan before refunding)",
          f"- States with most delivery complaints: " + ", ".join(f"{s} ({n})" for s, n in dl.customer_state.value_counts().head(3).items()),
          "", "## Urgent items needing a reply (sample)", ""]
urg = wk[(wk.status == "routed") & (wk.ai_urgency >= 4) & (wk.ai_needs_reply == True)].head(5)
for _, x in urg.iterrows():
    lines.append(f"- [{x.route}] order {str(x.order_id)[:8]}, {int(x.score)} stars: {str(x.ai_summary)[:140]}")
lines += ["", f"_Generated automatically by the {name} triage run._"]
open(f"{ROOT}/outputs/digest_{name}.md", "w").write("\n".join(lines))
print("\n".join(lines))
