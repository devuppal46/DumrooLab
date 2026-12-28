"""Generate a local, aggregate-only HTML snapshot of the staging database."""

from html import escape

import duckdb

from .load import FIELDS, PRIVATE


def normalization_section(db, schemas):
    if not db.execute("""SELECT 1 FROM information_schema.tables
            WHERE table_schema='clean' AND table_name='summary'""").fetchone():
        return ""
    for name in (*FIELDS, "medication_ingredients", "audit", "rule_counts", "summary"):
        schemas["clean." + name] = db.execute(f"DESCRIBE clean.{name}").fetchall()
    totals = db.execute("SELECT * FROM clean.summary ORDER BY source_file").fetchall()
    rules = db.execute("SELECT * FROM clean.rule_counts ORDER BY source_file, rule_name").fetchall()
    rows = "".join(f"<tr><th>{escape(name)}</th><td>{n:,}</td><td>{kept:,}</td>"
                   f"<td>{rejected:,}</td><td>{fixed:,}</td></tr>"
                   for name, n, kept, rejected, fixed in totals)
    changes = "".join(f"<tr><th>{escape(name)}</th><td>{escape(rule.replace('_', ' '))}</td>"
                      f"<td>{n:,}</td></tr>" for name, rule, n in rules)
    return f"""<h2>Normalization results</h2>
    <section><table><thead><tr><th>Source</th><th>Staged</th><th>Retained</th>
    <th>Rejected</th><th>Corrected</th></tr></thead><tbody>{rows}</tbody></table></section>
    <p>Corrected rows are included in retained counts. Rejected rows remain in staging.</p>
    <details><summary>Changes by rule</summary><p>A row may match several rules.</p>
    <section><table><thead><tr><th>Source</th><th>Rule</th><th>Rows</th></tr></thead>
    <tbody>{changes}</tbody></table></section></details>"""


def render(database):
    with duckdb.connect(str(database), read_only=True) as db:
        totals = db.execute("SELECT * FROM summary ORDER BY source_file").fetchall()
        reasons = db.execute("SELECT reason, count(*) FROM audit GROUP BY reason ORDER BY reason").fetchall()
        schemas = {}
        for table in (*FIELDS, "audit", "summary"):
            schemas[table] = db.execute(f"DESCRIBE {table}").fetchall()
        normalization = normalization_section(db, schemas)

    rows = []
    for filename, *counts in totals:
        cells = "".join(f"<td>{n:,}</td>" for n in counts)
        rows.append(f"<tr><th>{escape(filename)}</th>{cells}</tr>")
    cards = []
    for table, columns in schemas.items():
        fields = "".join(f"<li>{escape(col)} <code>{escape(kind)}</code></li>"
                         for col, kind, *_ in columns)
        cards.append(f"<details><summary>{table} <small>{len(columns)} columns</small></summary>"
                     f"<ul>{fields}</ul></details>")
    audit = " · ".join(f"{escape(reason.replace('_', ' ').capitalize())} ({n:,})"
                       for reason, n in reasons)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Clinical data | DuckDB overview</title>
<style>
body{{max-width:920px;margin:5vh auto;padding:0 5%;background:#f5f8fa;color:#142f43;font:16px/1.5 system-ui}}
h1{{font-size:clamp(28px,5vw,40px);letter-spacing:-.04em;margin:.2em 0}}
h2{{font-size:20px;margin-top:1.6em}}
small,code{{color:#136961;font-weight:500}} header small{{letter-spacing:.1em;font-weight:bold}}
section{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;background:white;font-variant-numeric:tabular-nums}}
td,th{{padding:11px;text-align:right;border-bottom:1px solid #dae2e7}}
th:first-child{{text-align:left}} thead{{background:#18394d;color:white}}
article{{display:grid;grid-template-columns:repeat(auto-fit,minmax(285px,1fr));gap:10px;align-items:start}}
details{{padding:14px;background:white;border:1px solid #dae2e7;border-radius:7px}}
summary{{cursor:pointer;font-weight:600}} summary small,code{{float:right}}
ul{{padding:0;list-style:none;font-size:14px}} li{{padding:4px 0;border-top:1px solid #eef2f4}}
</style>
<header><small>DUCKDB &nbsp; / &nbsp; LOCAL SNAPSHOT</small><h1>Clinical data overview</h1></header>
<p>Private staging database. This snapshot shows counts and column definitions only.</p>
<h2>Ingestion results</h2>
<section><table><thead><tr><th>Source</th><th>Input</th><th>Retained</th><th>Duplicates</th>
<th>Rejected</th></tr></thead><tbody>{''.join(rows)}</tbody></table></section>
<p><strong>Audit</strong> &nbsp; {audit or 'No rows removed'}</p>
{normalization}
<h2>Table schemas</h2><p>Expand a table to see its columns and data types.</p>
<article>{''.join(cards)}</article></html>"""


if __name__ == "__main__":
    database = PRIVATE / "clinical.duckdb"
    if not database.is_file():
        raise SystemExit("Run ingestion before generating the overview.")
    database.with_name("overview.html").write_text(render(database), encoding="utf-8")
    print("Saved ingestion/.private/overview.html")
