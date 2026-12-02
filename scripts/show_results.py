"""Print a short summary of what a run produced (row counts and classifier scores)."""

import sys

import duckdb

con = duckdb.connect(sys.argv[1], read_only=True)
for table in ["marts.dim_company", "marts.fct_filings", "marts.fct_financial_facts", "marts.fct_8k_events"]:
    print(f"{table:32} {con.execute(f'select count(*) from {table}').fetchall()[0][0]:>6} rows")
print()
print(
    con.sql("""
    select classifier, filings_scored,
           round(exact_match_rate, 2) as exact_match,
           round(micro_precision, 2) as precision,
           round(micro_recall, 2) as recall,
           round(micro_f1, 2) as f1
    from marts.llm_8k_eval_summary
""")
)
