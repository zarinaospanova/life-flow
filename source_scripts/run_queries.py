"""Run every query in business_queries.sql and save results (markdown + JSON for the prototype)."""
import sqlite3, re, json, sys
db, sqlfile, md_out, json_out = sys.argv[1:5]
con = sqlite3.connect(db)
text = open(sqlfile).read()
blocks = re.split(r"\n(?=-- Q\d+\.)", text)
results = []
md = ["# LifeFlow - SQL query results\n", "Database: synthetic LifeFlow dataset (2024-12-03 to 2026-12-02). \"Today\" = 2026-12-02.\n"]
for b in blocks:
    m = re.match(r"-- (Q\d+)\. (.*)", b)
    if not m: continue
    qid, question = m.group(1), m.group(2).strip()
    sql = "\n".join(l for l in b.splitlines() if not l.startswith("--")).strip().rstrip(";")
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]; rows = cur.fetchall()
    results.append(dict(id=qid, question=question, sql=sql, columns=cols, rows=rows))
    md.append(f"\n## {qid}. {question}\n\n```sql\n{sql};\n```\n")
    md.append("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols))
    for r in rows[:20]:
        md.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    if len(rows) > 20: md.append(f"\n_…{len(rows) - 20} more rows_")
    md.append("")
open(md_out, "w").write("\n".join(md))
json.dump(results, open(json_out, "w"))
for r in results:
    print(r["id"], r["question"][:60], "->", len(r["rows"]), "rows; first:", r["rows"][:2])
