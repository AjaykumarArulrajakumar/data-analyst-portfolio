"""Scheduled runner: triage every review created since the last run, append results, save state.
Usage:
  python src/run.py --model baseline                 # process everything new since last run
  python src/run.py --model claude --limit 300       # real LLM on a sample (needs ANTHROPIC_API_KEY)
  python src/run.py --model baseline --simulate-days 14   # replay the last 14 days as 14 daily runs
"""
import argparse, json, os, sys, time, logging
from datetime import timedelta
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from pipeline import triage, to_row
from models import get_model

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("run")

def load():
    df = pd.read_csv(f"{ROOT}/data/reviews_with_orders.csv")
    df["created_at"] = pd.to_datetime(df.created_at, format="mixed", errors="coerce")
    df = df[df.created_at.notna()]
    df["is_late"] = df.is_late.astype("Int64")
    return df

def process(batch, model, model_name):
    rows = []
    t0 = time.time()
    for rec in batch.to_dict("records"):
        rec = {k: (None if pd.isna(v) else v) for k, v in rec.items()}
        r = to_row(triage(rec, model))
        r.update(order_id=rec["order_id"], score=rec["score"], is_late=rec["is_late"], created_at=str(rec["created_at"]),
                 customer_state=rec["customer_state"], model=model_name)
        rows.append(r)
    out = pd.DataFrame(rows)
    log.info("%s: %d reviews in %.1fs | routed %d | human %d | skipped %d", model_name, len(out), time.time() - t0,
             (out.status == "routed").sum(), (out.status == "needs_human").sum(), (out.status == "skipped").sum())
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="baseline", choices=["baseline", "claude"])
    ap.add_argument("--limit", type=int, default=0, help="stratified sample size (for paid LLM runs)")
    ap.add_argument("--simulate-days", type=int, default=0)
    a = ap.parse_args()
    df, model = load(), get_model(a.model)
    res_path, state_path = f"{ROOT}/outputs/triage_{a.model}.csv", f"{ROOT}/outputs/state_{a.model}.json"

    if a.limit:  # evaluation sample: equal share of each star rating, reviews with text only
        tx = df[df.text.notna()]
        s = pd.concat([tx[tx.score == k].sample(min((tx.score == k).sum(), a.limit // 5), random_state=7) for k in range(1, 6)])
        process(s, model, a.model).to_csv(f"{ROOT}/outputs/triage_{a.model}_sample.csv", index=False); return

    if a.simulate_days:  # replay: everything before the window in one run, then one run per day
        end = df.created_at.max().normalize()
        cuts = [end - timedelta(days=a.simulate_days - i) for i in range(a.simulate_days + 1)]
        runs, first = [], df[df.created_at < cuts[0]]
        runs.append(("backlog", first))
        for d0, d1 in zip(cuts[:-1], cuts[1:]):
            runs.append((d1.date().isoformat(), df[(df.created_at >= d0) & (df.created_at < d1)]))
        runs.append(((end + timedelta(days=1)).date().isoformat(), df[df.created_at >= end]))
        log_rows, outs = [], []
        for label, b in runs:
            o = process(b, model, a.model); outs.append(o)
            log_rows.append({"run": label, "reviews": len(b), "routed": int((o.status == "routed").sum()) if len(o) else 0,
                             "needs_human": int((o.status == "needs_human").sum()) if len(o) else 0})
        pd.concat(outs).to_csv(res_path, index=False)
        pd.DataFrame(log_rows).to_csv(f"{ROOT}/outputs/run_log_{a.model}.csv", index=False)
        json.dump({"last_created_at": str(df.created_at.max())}, open(state_path, "w")); return

    last = json.load(open(state_path))["last_created_at"] if os.path.exists(state_path) else None
    new = df if last is None else df[df.created_at > pd.Timestamp(last)]
    if new.empty:
        log.info("nothing new since %s", last); return
    o = process(new, model, a.model)
    o.to_csv(res_path, mode="a", header=not os.path.exists(res_path), index=False)
    json.dump({"last_created_at": str(new.created_at.max())}, open(state_path, "w"))

if __name__ == "__main__":
    main()
