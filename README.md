# Data analyst portfolio: Ajaykumar Arulrajakumar

Seven SQL, Python, Power BI and AI projects. Each one starts from a business question and ends in a recommendation with the numbers behind it. Each one also notes what the data can't show.

| # | Project | Data | Headline result | Folder |
|---|---|---|---|---|
| 1 | E-commerce delivery deep dive (ShopNest) | Real: 96,455 Olist orders | When a seller misses the ship-by date, the order is 3.9x as likely to arrive late. An order 8+ days late drops the average review from 4.28 to 1.69 stars | [01-shopnest-delivery-deep-dive](01-shopnest-delivery-deep-dive) |
| 2 | AI customer review triage pipeline | Real: 99,173 reviews | Scheduled GenAI triage with redaction, schema checks, business rules, routing to 6 teams and 10 tests | [02-ai-review-triage](02-ai-review-triage) |
| 3 | Payment failure analysis and churn risk | Synthetic (method demo) | Users with 2+ failures churn at 33.4% vs 7.9% for everyone else | [03-case-studies](03-case-studies) (`p3_*`) |
| 4 | Airline delay cascade and schedule resilience | Real: 336,776 US BTS flights | Each inbound delay minute adds 0.53 min to the next departure | [03-case-studies](03-case-studies) (`p2_*`) |
| 5 | Retail demand and inventory optimisation | Real: 541,909 UCI invoice lines, plus a synthetic inventory set | 21% of SKUs earn 80% of revenue; 643 at-risk customers hold £1.03m | [03-case-studies](03-case-studies) (`p4_*`) |
| 6 | Supplier scorecard and logistics mode analysis | Real: 10,324 USAID shipments, plus a synthetic scorecard | Air is 90.4% on time vs 82.5% for ocean, at about 6x the cost per kg | [03-case-studies](03-case-studies) (`p5_*`) |
| 7 | Food delivery: the on-time promise | Real: 45,593 orders, plus synthetic store data | Riders rated below 4.5 take 35.0 min vs 24.4 min | [03-case-studies](03-case-studies) (`p1_*`) |

ShopNest promise rule: on held-out 2018 orders, a route-level 95th-percentile promise with a peak-season buffer cut late deliveries from 7.7% to 3.9%. The catch is a longer promise, 22.8 to 28.0 days on average. The real fix is operational.

## Stack
SQL (PostgreSQL syntax, run in DuckDB): CTEs, window functions, cohort joins, percentiles. Python (pandas, SciPy, matplotlib), statistical testing, Power BI, LLM APIs with JSON Schema, pytest and GitHub Actions.

## Rerunning
Each folder's README lists the steps. The raw datasets are public (Olist, UCI Online Retail, US BTS flights, USAID SCMS, food delivery) and are not committed here because of their size.

## Portfolio site
[`site/index.html`](site/index.html) is the portfolio website as one self-contained file.

## Contact
vtsa.ajaykumar@gmail.com · [LinkedIn](https://www.linkedin.com/in/a-ajaykumar/)
