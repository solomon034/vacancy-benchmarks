"""Check this fictional benchmark release from its CSVs using SQLite and the Python standard library."""

import argparse
import csv
import json
import math
import posixpath
import runpy
import sqlite3
import statistics
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
START, QUARTER, CUTOFF = "2025-01-01", "2025-04-01", "2025-06-30"
SCHEMAS = {
    "turns": "turn_id unit_id move_out available_on ready_yes listing_start fallback_post_date",
    "listing_events": "event_id turn_id event_type event_date",
    "applications": "app_id turn_id received approved status converted_on",
    "leases": "lease_id unit_id turn_id app_id signed_on lease_start move_in lease_type",
    "showings": "showing_id app_id turn_id showing_date status",
    "inventory": "unit_id snapshot_date status",
    "charges": "charge_id lease_id charge_date category charged paid",
}
DATE_FIELDS = set("move_out available_on ready_yes listing_start fallback_post_date event_date received approved converted_on signed_on lease_start move_in showing_date snapshot_date charge_date".split())


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def equal(actual, expected, label):
    if isinstance(expected, (float, int)) and isinstance(actual, (float, int)):
        require(math.isclose(actual, expected, rel_tol=1e-7, abs_tol=1e-7),
                f"{label}: got {actual}, expected {expected}")
    else:
        require(actual == expected, f"{label}: got {actual!r}, expected {expected!r}")


def read_sources():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    for table, names in SCHEMAS.items():
        columns = names.split()
        with (ROOT / "data" / (table + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            require(set(columns) <= set(reader.fieldnames or []), f"Missing columns in {table}")
            rows = []
            for record in reader:
                values = [record[key] or None for key in columns]
                for key in DATE_FIELDS.intersection(columns):
                    if record[key]:
                        equal(date.fromisoformat(record[key]).isoformat(), record[key], f"{table}.{key}")
                rows.append(values)
        primary_key = "unit_id, snapshot_date" if table == "inventory" else columns[0]
        require(all(r[0] is not None for r in rows), f"Missing key in {table}")
        db.execute(f"CREATE TABLE {table} ({', '.join(columns)}, PRIMARY KEY ({primary_key}))")
        db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' for _ in columns)})", rows)
    return db


def series(values):
    values = sorted(values)
    if not values:
        return {"n": 0, "value": None, "p25": None}
    position = (len(values) - 1) / 4
    i = math.floor(position)
    q1 = values[i] + (position - i) * (values[math.ceil(position)] - values[i])
    return {"n": len(values), "value": statistics.median(values), "p25": q1}


def source_rows(db):
    def check_links(child, key, parent, parent_key=None):
        missing = db.execute(f"""SELECT COUNT(*) FROM {child} AS c
            LEFT JOIN {parent} AS p ON c.{key} = p.{parent_key or key}
            WHERE c.{key} IS NOT NULL AND p.{parent_key or key} IS NULL""").fetchone()[0]
        equal(missing, 0, f"Orphaned {child}.{key}")

    for child in ("listing_events", "applications", "leases", "showings"):
        check_links(child, "turn_id", "turns")
    for child in ("leases", "showings"):
        check_links(child, "app_id", "applications")
    check_links("charges", "lease_id", "leases")
    for child in ("leases", "showings"):
        bad = db.execute(f"""SELECT COUNT(*) FROM {child} c JOIN applications a USING (app_id)
            WHERE a.turn_id != c.turn_id""").fetchone()[0]
        equal(bad, 0, f"{child} points to an application on another turn")
    return db


def calculate(db):
    params = {"s": START, "q": QUARTER, "c": CUTOFF}
    def rows(query):
        return list(db.execute(query, params))

    metrics = {}
    all_turns = rows("""SELECT t.*, l.move_in, l.lease_start,
        (SELECT MIN(n.lease_start) FROM leases n
         WHERE n.unit_id=t.unit_id AND n.lease_type='new' AND n.lease_start>=t.move_out) AS next_start,
        (SELECT MIN(e.event_date) FROM listing_events e
         WHERE e.turn_id=t.turn_id AND e.event_type='first_post' AND e.event_date<=:c) AS first_post,
        (SELECT MIN(a.approved) FROM applications a
         WHERE a.turn_id=t.turn_id AND a.approved BETWEEN t.listing_start AND :c) AS first_approval
        FROM turns t LEFT JOIN leases l ON l.turn_id=t.turn_id AND l.lease_type='new'
        WHERE t.move_out BETWEEN :s AND :c ORDER BY t.turn_id""")
    durations = {key: [] for key in ("all", "leased", "post", "market", "available", "ready", "select")}
    def elapsed(a, b):
        return (date.fromisoformat(b) - date.fromisoformat(a)).days

    def add(key, start, end):
        if start and end and start <= end <= CUTOFF:
            durations[key].append(elapsed(start, end))

    for r in all_turns:
        add("all", r["move_out"], min(CUTOFF, r["move_in"] or r["lease_start"] or CUTOFF))
        add("leased", r["move_out"], r["next_start"])
        add("post", r["move_out"], r["first_post"])
        add("market", r["first_post"], r["lease_start"])
        if r["available_on"] and r["ready_yes"] and r["lease_start"] and max(r["available_on"],r["ready_yes"])<=r["lease_start"]:
            add("available", r["available_on"], r["lease_start"])
            add("ready", r["ready_yes"], r["lease_start"])
        add("select", r["listing_start"], r["first_approval"])
    for i, key in enumerate(("all", "leased", "post", "market", "ready", "select"), start=1):
        metrics[i] = series(durations[key])
        metrics[i]["eligible"] = len(all_turns)
    require(any((r["move_in"] or r["lease_start"] or "") > CUTOFF for r in all_turns),
            "Fixture needs a stored future endpoint for the as-of rule")
    require(any(not r["first_post"] for r in all_turns), "Fixture needs a missing original post")
    require(any(not r["first_post"] and r["fallback_post_date"] for r in all_turns),
            "A fallback must remain outside confirmed first-post coverage")

    leases = rows("""SELECT l.*, a.approved FROM leases l LEFT JOIN applications a USING (app_id)
        WHERE l.lease_type='new' AND l.signed_on BETWEEN :s AND :c""")
    approval_gaps = [elapsed(r["approved"], r["signed_on"]) for r in leases if r["approved"]]
    require({300, 301} <= set(approval_gaps), "Missing adjacent 300/301-day boundary records")
    metrics[7] = series(d for d in approval_gaps if 0 <= d <= 300)
    metrics[8] = series(elapsed(r["signed_on"], r["lease_start"]) for r in leases
                        if r["lease_start"] and r["signed_on"] <= r["lease_start"] <= CUTOFF)
    for i in (7, 8):
        metrics[i]["eligible"] = len(leases)

    inventory = rows("SELECT status FROM inventory WHERE snapshot_date=:c AND status IN ('occupied','vacant')")
    occupied = sum(r[0] == "occupied" for r in inventory)
    metrics[9] = {"value": 100 * occupied / len(inventory), "occupied": occupied,
                  "eligible": len(inventory)}
    signed = rows("""SELECT DISTINCT lease_id, app_id, turn_id, signed_on FROM leases
        WHERE lease_type='new' AND signed_on BETWEEN :q AND :c""")
    windows = {}
    for window in (START, QUARTER):
        visits = list(db.execute("""SELECT showing_id, app_id, turn_id, showing_date FROM showings
            WHERE status='completed' AND showing_date BETWEEN ? AND ?
            ORDER BY showing_id""", (window, CUTOFF)))
        pairs = {(v["showing_id"], l["lease_id"]) for v in visits for l in signed
                 if v["app_id"] and v["app_id"] == l["app_id"] and v["turn_id"] == l["turn_id"]
                 and v["showing_date"] <= l["signed_on"]}
        matched = sorted({vid for vid, lid in pairs})
        matched_leases = {lid for vid, lid in pairs}
        windows[window] = {
            "matched": matched, "unmatched_visits": [r["showing_id"] for r in visits if r["showing_id"] not in matched],
            "unmatched_leases": [r["lease_id"] for r in signed if r["lease_id"] not in matched_leases],
            "signed": sorted(r["lease_id"] for r in signed), "ratio": len(matched) / len(signed),
        }
    metrics[10] = {"value": windows[QUARTER]["ratio"], "eligible": len(signed),
                   "matched": len(windows[QUARTER]["matched"])}
    require(len(windows[START]["matched"]) > metrics[10]["matched"],
            "Six-month example must include additional visits")
    require(windows[QUARTER]["unmatched_visits"] and windows[QUARTER]["unmatched_leases"],
            "Quarter must preserve and expose unmatched visits and leases")

    charges = rows("""SELECT c.* FROM charges c JOIN leases l USING (lease_id)
        WHERE l.lease_type='new' AND l.signed_on BETWEEN :q AND :c
          AND c.charge_date BETWEEN :q AND :c AND c.category IN ('ancillary','billback')""")
    amounts = {}
    for field in ("charged", "paid"):
        for flag in ("including", "excluding"):
            included = [r for r in charges if flag == "including" or r["category"] != "billback"]
            total = sum((Decimal(r[field]) for r in included), Decimal(0))
            amounts[field, flag] = {"total": float(total), "per_lease": float(total / len(signed)),
                                   "rows": len(included), "ids": sorted(r["charge_id"] for r in included)}
    metrics[11] = {"value": amounts["charged", "including"]["per_lease"], "eligible": len(signed),
                   "n": len(charges)}
    return metrics, durations, windows, amounts


def check_examples(db, windows, output):
    demos = {row["app_id"]: row for row in output["details"]["timelines"]}
    equal(set(demos), {"A04", "A06"}, "Timeline examples")
    for app_id, detail in demos.items():
        source = db.execute("""SELECT a.*, l.lease_id, l.signed_on FROM applications a
            LEFT JOIN leases l USING (app_id) WHERE a.app_id=?""", (app_id,)).fetchone()
        source_events = [("Completed showing", row["showing_date"], row["showing_id"])
                         for row in db.execute("""SELECT showing_date, showing_id FROM showings
                             WHERE app_id=? AND status='completed' ORDER BY showing_date,showing_id""", (app_id,))]
        for label, col, key in (("Application received", "received", app_id), ("Approval recorded", "approved", app_id),
                                ("Lease signed", "signed_on", source["lease_id"]),
                                ("Conversion recorded", "converted_on", app_id)):
            source_events.append((label, source[col] or "", key or ""))
        equal([(event["event"], event["date"], event["source_id"]) for event in detail["events"]],
              source_events, f"{app_id} published event identifiers and missing dates")
        equal(detail["status"], source["status"], f"{app_id} recorded status")
    timeline = db.execute("""SELECT a.received, a.status, a.converted_on, l.signed_on,
        (SELECT MIN(s.showing_date) FROM showings s WHERE s.app_id = a.app_id AND s.status='completed') AS showing
        FROM applications a LEFT JOIN leases l USING (app_id) WHERE a.app_id='A04'""").fetchone()
    equal(tuple(timeline), ("2025-04-15", "tenant", "2025-04-29", "2025-04-28", "2025-04-10"),
          "A04 dated events; signing and conversion dates differ")
    unknown = db.execute("""SELECT a.received, a.status, a.converted_on, l.signed_on
        FROM applications a LEFT JOIN leases l USING (app_id) WHERE a.app_id='A06'""").fetchone()
    equal(tuple(unknown), ("2025-05-27", "tenant", None, None), "A06 preserves missing dates")
    equal(windows[QUARTER]["matched"], "S03 S04 S05 S06 S08 S09".split(), "Aligned showing IDs")
    equal(sorted(set(windows[START]["matched"]) - set(windows[QUARTER]["matched"])),
          "S01 S02 S07".split(), "Earlier visits admitted by changing only the window")
    equal(windows[QUARTER]["unmatched_visits"], ["S10", "S11"], "Unmatched completed quarter visits")
    equal(windows[QUARTER]["unmatched_leases"], ["L04"], "Signed lease without a qualifying visit")
    equal(windows[START]["signed"], windows[QUARTER]["signed"], "Fixed denominator across Notes comparison")
    future = db.execute("""SELECT CAST(julianday(?) - julianday(t.move_out) AS INT) AS elapsed,
        CAST(julianday(l.lease_start) - julianday(t.move_out) AS INT) AS full_gap
        FROM turns t JOIN leases l USING (turn_id) WHERE t.turn_id='T06'""", (CUTOFF,)).fetchone()
    equal(tuple(future), (29, 41), "T06 capped exposure vs future date")
    post = db.execute("""SELECT MIN(CASE WHEN event_type='first_post' THEN event_date END),
        MIN(CASE WHEN event_type='repost' THEN event_date END) FROM listing_events WHERE turn_id='T03'""").fetchone()
    equal(tuple(post), ("2025-04-07", "2025-04-09"), "T03 recovered original and later repost")
    grouping = db.execute("""SELECT a.app_id AS first_app,
        (SELECT l.app_id FROM leases l WHERE l.turn_id=a.turn_id AND l.lease_type='new')
        FROM applications a WHERE a.turn_id='T01' ORDER BY a.approved, a.app_id LIMIT 1""").fetchone()
    equal(tuple(grouping), ("A01", "A02"), "First approval and eventual signer may differ")
    boundary_sql = """SELECT treatment FROM (
        SELECT CASE WHEN (julianday(l.signed_on)-julianday(a.approved)) BETWEEN 0 AND 300
        THEN 'included' ELSE 'excluded' END AS treatment
        FROM leases l JOIN applications a USING (app_id) WHERE a.app_id=?)"""
    equal(db.execute(boundary_sql, ("A10",)).fetchone()[0], "included", "Original 300-day edge")
    equal(db.execute(boundary_sql, ("A11",)).fetchone()[0], "excluded", "Original 301-day edge")
    db.execute("SAVEPOINT just_inside")
    try:
        db.execute("UPDATE applications SET approved = date(approved, '+1 day') WHERE app_id='A10'")
        interval = db.execute("""SELECT julianday(l.signed_on)-julianday(a.approved) FROM leases l
            JOIN applications a USING (app_id) WHERE a.app_id='A10'""").fetchone()[0]
        equal(interval, 299, "Temporary 299-day case")
        equal(db.execute(boundary_sql, ("A10",)).fetchone()[0], "included", "299-day case included")
    finally:
        db.execute("ROLLBACK TO just_inside")
        db.execute("RELEASE just_inside")
    db.execute("SAVEPOINT same_day_turn")
    try:
        db.execute("UPDATE turns SET move_out='2025-01-26' WHERE turn_id='T01'")
        _, altered, _, _ = calculate(db)
        require(0 in altered["leased"], "Same-unit lease start on move-out day must enter as zero days")
    finally:
        db.execute("ROLLBACK TO same_day_turn")
        db.execute("RELEASE same_day_turn")


def workbook_sheet(archive, sheet_name):
    """Extract formulas and cached numbers without Excel or a spreadsheet library."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    relation = next(s for s in workbook.findall("m:sheets/m:sheet", ns) if s.get("name") == sheet_name)
    rel_id = relation.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    target = next(r.get("Target") for r in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
                  if r.get("Id") == rel_id)
    target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
    shared = []
    if "xl/sharedStrings.xml" in archive.namelist():
        strings = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        shared = ["".join(t.text or "" for t in s.iterfind(".//m:t", ns)) for s in strings]
    cells = {}
    for c in ET.fromstring(archive.read(target)).iterfind(".//m:c", ns):
        raw = c.findtext("m:v", namespaces=ns)
        typ = c.get("t")
        if typ == "inlineStr":
            value = "".join(t.text or "" for t in c.iterfind(".//m:t", ns))
        elif raw is None:
            value = None
        elif typ == "s":
            value = shared[int(raw)]
        elif typ in (None, "n"):
            value = float(raw)
        else:
            value = raw
        cells[c.get("r")] = (value, c.findtext("m:f", namespaces=ns))
    return cells


def verify_book(path, metrics, durations, amounts):
    with ZipFile(path) as archive:
        cells = workbook_sheet(archive, "Baseline")
        money_cells = workbook_sheet(archive, "Money")

    def compare_cell(address, value, *, formula=False):
        actual, expression = cells.get(address, (None, None))
        equal(actual, value, f"Baseline!{address}")
        if formula:
            require(expression, f"Expected a live formula in Baseline!{address}")

    durations_in_order = [
        (i, metrics[i]) for i in range(1, 5)
    ] + [(5, series(durations["available"])), (5, series(durations["ready"]))] + [
        (i, metrics[i]) for i in range(6, 9)
    ]
    for row, (metric_id, stats) in enumerate(durations_in_order, start=7):
        compare_cell(f"A{row}", metric_id)
        compare_cell(f"C{row}", stats["value"], formula=True)
        compare_cell(f"D{row}", stats["p25"], formula=True)
        compare_cell(f"E{row}", stats["n"], formula=True)
        compare_cell(f"F{row}", metrics[metric_id]["eligible"])
        if metric_id in (5, 7, 8):
            compare_cell(f"G{row}", None)
    compare_cell("C16", metrics[9]["value"] / 100, formula=True)
    compare_cell("E16", metrics[9]["occupied"], formula=True)
    compare_cell("F16", metrics[9]["eligible"], formula=True)
    compare_cell("C17", metrics[10]["value"], formula=True)
    compare_cell("E17", metrics[10]["matched"], formula=True)
    compare_cell("F17", metrics[10]["eligible"], formula=True)
    compare_cell("G17", "Track")
    for row, key in enumerate((("charged", "including"), ("charged", "excluding"),
                               ("paid", "including"), ("paid", "excluding")), 18):
        compare_cell(f"C{row}", amounts[key]["per_lease"], formula=True)
        compare_cell(f"E{row}", amounts[key]["rows"], formula=True)
        compare_cell(f"F{row}", metrics[11]["eligible"], formula=True)
        compare_cell(f"G{row}", "Track")
        money_row = row - 13
        for col, target in (("B", amounts[key]["total"]), ("C", metrics[11]["eligible"]),
                            ("D", amounts[key]["per_lease"])):
            address = f"{col}{money_row}"
            actual, expression = money_cells.get(address, (None, None))
            equal(actual, target, f"Money!{address}")
            require(expression, f"Expected a live formula in Money!{address}")


def verify_json(output, expected, durations, windows, amounts):
    def displayed(amount):
        return float(Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    results = {r["id"]: r for r in output["metrics"]}
    equal(sorted(results), list(range(1, 12)), "IDs in results.json")
    for i in range(1, 12):
        value = displayed(expected[i]["value"]) if i in (9, 11) else expected[i]["value"]
        equal(results[i]["value"], value, f"Metric {i} result")
        equal(results[i]["denominator"], expected[i]["eligible"], f"Metric {i} available population")
        if i <= 8:
            for name in ("n", "p25"):
                equal(results[i][name], expected[i][name], f"Metric {i} {name}")
        if i in (5, 7, 8, 10, 11):
            equal(results[i]["comparison"], "Track" if i >= 10 else None, f"Metric {i} comparison")
    equal(results[11]["n"], expected[11]["n"], "Eligible charge rows")
    for key, source in (("available_on", "available"), ("ready_yes", "ready")):
        for field, expected_value in series(durations[source]).items():
            equal(results[5]["series"][key][field], expected_value, f"Metric 5 {key} {field}")
    for row, n, denom in ((9, expected[9]["occupied"], expected[9]["eligible"]),
                          (10, expected[10]["matched"], expected[10]["eligible"])):
        equal(results[row]["n"], n, f"Metric {row} numerator")
        equal(results[row]["denominator"], denom, f"Metric {row} denominator")
    for key, pair in (("charged_all", ("charged", "including")), ("charged_ex_billbacks", ("charged", "excluding")),
                      ("paid_all", ("paid", "including")), ("paid_ex_billbacks", ("paid", "excluding"))):
        detail = results[11]["series"][key]
        equal(detail["value"], displayed(amounts[pair]["per_lease"]), f"Metric 11 {key} per lease")
        equal(detail["total"], amounts[pair]["total"], f"Metric 11 {key} charge-date total")
        equal(detail["n"], expected[11]["eligible"], f"Metric 11 {key} denominator")
        equal(sorted(detail["charge_ids"]), amounts[pair]["ids"], f"Metric 11 {key} charge IDs")
    for key, start in (("mixed", START), ("aligned", QUARTER)):
        public = output["details"]["windows"][key]
        calc = windows[start]
        equal(public["start"], start, f"{key} visit start")
        equal(public["end"], CUTOFF, f"{key} visit end")
        equal(sorted(public["lease_ids"]), calc["signed"], f"{key} signed cohort")
        equal(sorted(public["included_ids"]), calc["matched"], f"{key} qualifying visits")
        equal(sorted(public["unmatched_ids"]), sorted(calc["unmatched_visits"]), f"{key} unlinked visits")
        equal(sorted(l for l, count in public["visits_by_lease"].items() if count == 0),
              sorted(calc["unmatched_leases"]), f"{key} leases lacking an eligible visit")
        equal(public["ratio"], calc["ratio"], f"{key} Notes result")


def check_rebuild_and_boundary(output):
    # Expected figures came from the SQLite reconstruction. Only this additional
    # regression test executes the main builder against a changed input row.
    build = runpy.run_path(str(ROOT / "build.py"))["build"]
    equal(build(), output, "Fresh public builder output and staged results.json")
    original_reader = build.__globals__["read_export"]
    def temporary_records(name):
        records = original_reader(name)
        if name == "applications":
            row = next(r for r in records if r["app_id"] == "A10")
            row["approved"] = "2024-07-15"
        if name == "turns":
            row = next(r for r in records if r["turn_id"] == "T01")
            row["move_out"] = "2025-01-26"
        return records
    with patch.dict(build.__globals__, {"read_export": temporary_records}):
        changed = build()
    same_day = next(t for t in changed["details"]["turns"] if t["turn_id"] == "T01")
    equal(same_day["next_lease_id"], "L01", "Same-day same-unit lease selected")
    equal(same_day["m2_days"], 0, "Published model same-day M2 gap")
    def lease_details(result, lease_id):
        return next(row for row in result["details"]["leases"] if row["lease_id"] == lease_id)
    for result, lease_id, raw, used in ((changed, "L10", 299, 299),
                                       (output, "L10", 300, 300), (output, "L11", 301, None)):
        row = lease_details(result, lease_id)
        equal(row["approval_to_signing_raw"], raw, "Published model unfiltered gap")
        equal(row["m7_days"], used, f"Published model {raw}-day cutoff")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, default=ROOT / "leasing-benchmarks.xlsx",
                        help="check a separately recalculated workbook against the same source CSVs")
    args = parser.parse_args()
    db = source_rows(read_sources())
    expected, durations, windows, amounts = calculate(db)
    output = json.loads((ROOT / "results.json").read_text(encoding="utf-8-sig"))
    check_examples(db, windows, output)
    verify_json(output, expected, durations, windows, amounts)
    check_rebuild_and_boundary(output)
    verify_book(args.workbook, expected, durations, amounts)
    for i, result in expected.items():
        print(f"PASS metric {i:02} | {result['value']:g}")
    print("PASS all 11 metrics, source keys, eligible record counts, lower quartiles, comparison decisions and workbook formulas/caches")
    print("PASS dual readiness dates, same-day lease start, missing posts, future-endpoint cap and 299/300/301-day proxy boundary")
    for start, detail in windows.items():
        print(f"{start} through {CUTOFF}: matched visits {', '.join(detail['matched'])}; "
              f"fixed signed leases {', '.join(detail['signed'])}; "
              f"{len(detail['matched'])}/{len(detail['signed'])} = {detail['ratio']:g}")
    for (field, scope), values in amounts.items():
        print(f"{field}, {scope} billbacks: {values['total']:.2f} / {expected[11]['eligible']} = {values['per_lease']:.2f}")


if __name__ == "__main__":
    main()
