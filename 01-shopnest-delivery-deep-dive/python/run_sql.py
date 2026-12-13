"""Run a project SQL script statement by statement in DuckDB and print each result.
Usage: python run_sql.py sql/p3_payments_churn.sql   (run from the pack folder)
"""
import sys, re, duckdb, pandas as pd

pd.set_option("display.width", 200, "display.max_columns", 30)
path = sys.argv[1]
text = open(path).read()
con = duckdb.connect()
# split on semicolons at line ends; keep the comment header above each query
chunks = [c.strip() for c in re.split(r";\s*\n", text) if c.strip()]
out = []
for c in chunks:
    lines = [l for l in c.splitlines() if not l.strip().startswith("--")]
    sql = "\n".join(lines).strip()
    title = next((l.strip("- ").strip() for l in c.splitlines() if l.strip().startswith("-- Q")), None)
    if not sql:
        continue
    res = con.execute(sql)
    if title:
        df = res.df()
        block = f"\n=== {title} ===\n{df.to_string(index=False)}"
        print(block)
        out.append(block)
open(path.replace("/sql/", "/results/").replace(".sql", "_results.txt"), "w").write("\n".join(out))
