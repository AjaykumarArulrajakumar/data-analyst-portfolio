"""Run the SQL and write data/weekly_facts.json, the input file for the n8n workflow."""
import json, duckdb
con = duckdb.connect()
con.execute(open("sql/weekly_facts.sql").read())
q = lambda s: [dict(zip([d[0] for d in con.description], r)) for r in con.execute(s).fetchall()]
weeks = q("SELECT * FROM wk ORDER BY week")
countries = q("SELECT * FROM wk_country ORDER BY week, revenue DESC")
tc = {r["week"]: r for r in q("SELECT * FROM wk_top_customer")}
to = {r["week"]: r for r in q("SELECT * FROM wk_top_order")}
ca = {r["week"]: r for r in q("SELECT * FROM wk_cancel")}
sw = {r["week"]: r for r in q("SELECT * FROM wk_customer_swing")}
mx = {r["week"]: r for r in q("SELECT * FROM wk_mix")}
out = []
for w in weeks:
    k = w["week"]
    row = {**w, "week": str(k),
           "countries": {c["country"]: c["revenue"] for c in countries if c["week"] == k},
           "top_customer": {kk: vv for kk, vv in tc.get(k, {}).items() if kk != "week"},
           "top_order": {kk: vv for kk, vv in to.get(k, {}).items() if kk != "week"},
           "cancel": {kk: vv for kk, vv in ca.get(k, {}).items() if kk != "week"},
           "customer_swing": {kk: vv for kk, vv in sw.get(k, {}).items() if kk != "week"},
           **{kk: vv for kk, vv in mx.get(k, {}).items() if kk != "week"}}
    out.append(row)
json.dump(out, open("data/weekly_facts.json", "w"), default=str, indent=1)
print(len(out), "weeks written")
