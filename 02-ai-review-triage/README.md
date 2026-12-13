# ShopNest AI review triage: an automated GenAI pipeline on real customer reviews

Every day, the pipeline reads new customer reviews from the ShopNest (Olist, Brazil) marketplace.
It classifies each one with an AI model, checks the answer against business rules and the order's real delivery record,
routes it to the right team, and publishes a weekly digest.

Built on the SkilloVilla `genai_ticket_triage_pipeline` pattern (validation, AI node, schema enforcement, rules, routing),
moved from invented sample tickets to 99,173 real reviews (42,825 with text).

## How a review flows

1. **Trigger:** `src/run.py` runs on a daily schedule (`.github/workflows/daily_triage.yml`) and picks up only reviews created since the last run (state file).
2. **Validation:** empty or very short text is skipped; prompt-injection attempts go straight to a person, and the model is never called.
3. **Privacy:** emails, Brazilian CPF numbers and phone numbers are redacted before any text leaves the system.
4. **AI node:** the model returns JSON: topic, sentiment, urgency 1 to 5, needs_reply, confidence, English summary (`config/prompt.md`). Rate limits and timeouts are retried with exponential backoff.
5. **Schema enforcement:** any reply that breaks the JSON contract goes to a person (`format_violation`).
6. **Business rules, using data the model never sees:**
   - a delivery complaint on an order the records show as on time is flagged before any refund;
   - a 1-star review the model calls positive goes to a person;
   - delivery and wrong-item complaints with 1 to 2 stars are raised to urgency 4 or more.
7. **Routing:** logistics, fulfilment, seller quality, seller operations, testimonials, or customer service tier 1.
8. **Reporting:** `src/evaluate.py` scores the run, and `src/digest.py` writes the weekly Markdown digest.

## Two interchangeable models

| Model | What it is | Status |
| --- | --- | --- |
| `baseline` | Portuguese keyword rules | Runs now; the benchmark |
| `claude` | Anthropic Claude via API, JSON output | Needs `ANTHROPIC_API_KEY` |

## Evaluation: scored against facts the model never sees

| Measure (all 42,825 reviews with text) | Baseline |
| --- | --- |
| Sentiment matches the customer's own stars | 66.5% |
| Negative reviews caught | 51.3% |
| Delivery-complaint tags on orders that really were late or undelivered | 55.2% |
| Late or undelivered orders caught as delivery complaints | 53.0% |
| Auto-routed / sent to a person | 66.8% / 33.2% |

The fair comparison with the LLM uses the same 300-review sample, 60 per star rating:
baseline sentiment 55.4%, negatives caught 47.5%, delivery precision 57.1%, delivery recall 58.3%, sent to a person 42.3%.

## Run it

```bash
pip install -r requirements.txt
python src/prepare_data.py <folder with the ShopNest CSVs>     # builds data/reviews_with_orders.csv (included)
pytest -q tests                                               # 10 tests
python src/run.py --model baseline --simulate-days 14         # backlog + 14 simulated daily runs
python src/evaluate.py baseline && python src/digest.py baseline
```

## Switch on the real AI model

```bash
pip install anthropic
set ANTHROPIC_API_KEY=your-key            # Windows; use export on Mac or Linux
python src/run.py --model claude --limit 300    # same 300-review sample as the baseline
python src/evaluate.py claude_sample            # compare with outputs/metrics_baseline_sample.json
```

A 300-review sample is roughly 150,000 input tokens on a small model; check current API pricing before running the full 42,825.
For the schedule, add the key as a GitHub repository secret named `ANTHROPIC_API_KEY`. The workflow then uses Claude automatically, and falls back to the baseline without a key.

## Outputs

- `triage_baseline.csv`: one row per review (status, route, topic, sentiment, urgency, flags)
- `run_log_baseline.csv`: per-run volumes from the 14-day replay
- `metrics_*.json`, `topics_*.csv`, `confusion_*.csv`, plus the charts `topics_baseline.png` and `confusion_baseline.png`
- `digest_baseline.md`: the weekly digest
