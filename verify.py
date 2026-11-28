"""Reconcile the fictional CSV exports, result file and saved Excel baseline.

Run with Python 3.9+ from any directory. The checks use only the standard
library. They read the model outputs without importing or running the model.
"""

import csv
import json
import sqlite3
from datetime import date
from math import isclose
from pathlib import Path
from statistics import median, quantiles
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
START, END = "2026-03-01", "2026-05-31"
KEYS = {
    "turnovers": "turn_id",
    "listings": "listing_id",
    "posting_events": "event_id",
    "applications": "application_id",
    "leases": "lease_id",
    "showings": "showing_id",
    "occupancy": "unit_id",
    "charges": "charge_id",
    "gl_mapping": "gl_code",
}


def equal(label, actual, expected):
    if isinstance(expected, (float, int)) and isinstance(actual, (float, int)):
        matched = isclose(actual, expected, abs_tol=1e-8)
    else:
        matched = actual == expected
    if not matched:
        raise ValueError(f"{label}: expected {expected!r}; found {actual!r}")


def read_exports():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE repeated_showing (showing_id TEXT NOT NULL)")
    for table, key in KEYS.items():
        with (ROOT / "data" / f"{table}.csv").open(encoding="utf-8-sig", newline="") as src:
            reader = csv.DictReader(src)
            names = reader.fieldnames
            if not names or key not in names or not all(n.isidentifier() for n in names):
                raise ValueError(f"{table}: missing key or invalid column names")
            columns = ", ".join(f'"{name}" TEXT' for name in names)
            db.execute(f'CREATE TABLE "{table}" ({columns}, PRIMARY KEY ("{key}"))')
            placeholders = ",".join("?" for _ in names)
            for row in reader:
                if not row[key].strip():
                    raise ValueError(f"{table}: empty {key}")
                try:
                    db.execute(f'INSERT INTO "{table}" VALUES ({placeholders})',
                               [row[name].strip() or None for name in names])
                except sqlite3.IntegrityError as exc:
                    saved = db.execute(f'SELECT * FROM "{table}" WHERE "{key}"=?', (row[key],)).fetchone()
                    if table != "showings" or list(saved) != [row[name].strip() or None for name in names]:
                        raise ValueError(f"{table}: unexpected or conflicting duplicate {key} = {row[key]}") from exc
                    db.execute("INSERT INTO repeated_showing VALUES (?)", (row[key],))
    return db


def workbook_values():
    """Load formula cells from Baseline by its sheet name, not sheet number."""
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    with ZipFile(ROOT / "leasing-benchmarks.xlsx") as book:
        sheets = ET.fromstring(book.read("xl/workbook.xml"))
        baseline = sheets.find(".//s:sheet[@name='Baseline']", ns)
        if baseline is None:
            raise ValueError("Workbook is missing Baseline")
        relid = baseline.get("{" + ns["r"] + "}id")
        rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == relid)
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        data = ET.fromstring(book.read(path))
        out = {}
        refs = [f"B{row}" for row in range(8, 20)] + [f"D{row}" for row in range(8, 16)]
        for ref in refs:
            cell = data.find(f".//s:c[@r='{ref}']", ns)
            if cell is None or cell.find("s:f", ns) is None:
                raise ValueError(f"Baseline!{ref}: missing formula")
            value = cell.findtext("s:v", namespaces=ns)
            if value is None:
                raise ValueError(f"Baseline!{ref}: missing saved result")
            out[ref] = float(value)
        return out


def values(db, sql, args=()):
    return [row[0] for row in db.execute(sql, args)]


def days(start, end):
    return (date.fromisoformat(end[:10]) - date.fromisoformat(start[:10])).days


def build_checks(db):
    # Match leases through the application and listing. A unit alone would
    # mix U001's March and April turns. No production model is imported here.
    db.execute("CREATE TABLE window(start TEXT, cutoff TEXT)")
    db.execute("INSERT INTO window VALUES (?, ?)", (START, END))
    db.executescript("""
        CREATE VIEW signings AS
        SELECT k.* FROM leases k, window w
        WHERE k.lease_type = 'new'
          AND date(k.signed_at) BETWEEN w.start AND w.cutoff;

        CREATE VIEW candidate_links AS
        SELECT l.listing_id, t.turn_id, count(*) OVER (PARTITION BY l.listing_id) AS possibilities
        FROM listings l JOIN turnovers t ON t.unit_id=l.unit_id CROSS JOIN window w
        WHERE l.listing_start_date BETWEEN date(t.move_out_date, '-7 days') AND COALESCE(t.turn_end_date, w.cutoff)
          AND date(l.listing_start_date)<=w.cutoff;
        CREATE VIEW clear_links AS SELECT * FROM candidate_links WHERE possibilities=1;

        CREATE VIEW started AS
        SELECT t.turn_id, k.lease_id, k.start_date, k.revenue_start_date, k.signed_at,
               CASE WHEN a.decision='approved' THEN a.decision_at END AS approved_at,
               row_number() OVER (
                   PARTITION BY t.turn_id ORDER BY k.start_date, k.lease_id
               ) AS start_order
        FROM turnovers t JOIN clear_links u ON u.turn_id=t.turn_id JOIN listings l USING(listing_id)
        JOIN applications a ON a.listing_id=l.listing_id
        JOIN leases k ON k.unit_id=t.unit_id AND k.application_id=a.application_id
        CROSS JOIN window w
        WHERE k.lease_type='new' AND k.status='executed' AND date(k.signed_at)<=w.cutoff
          AND k.start_date BETWEEN t.move_out_date AND w.cutoff;

        CREATE VIEW observations AS
        SELECT t.*, l.listing_id, l.listing_start_date, k.lease_id, k.start_date, k.signed_at,
               CASE WHEN k.revenue_start_date<=w.cutoff THEN k.revenue_start_date END AS revenue_start_date,
               k.approved_at AS winner_approval,
               (SELECT MIN(p.event_at) FROM posting_events p
                WHERE p.listing_id = l.listing_id AND p.event_type = 'publish'
                  AND date(p.event_at) <= w.cutoff) AS posted,
               (SELECT MIN(first.decision_at) FROM applications first
                WHERE first.listing_id = l.listing_id AND first.decision = 'approved'
                  AND date(first.decision_at) <= w.cutoff) AS first_approval
        FROM turnovers t CROSS JOIN window w
        LEFT JOIN clear_links u ON u.turn_id=t.turn_id
        LEFT JOIN listings l ON l.listing_id=u.listing_id
        LEFT JOIN started k ON k.turn_id=t.turn_id AND k.start_order=1
        WHERE t.move_out_date BETWEEN w.start AND w.cutoff;

        CREATE VIEW visits AS
        SELECT s.showing_id, s.application_id, a.application_id AS known_app, k.lease_id
        FROM showings s CROSS JOIN window w
        LEFT JOIN applications a ON s.application_id = a.application_id
        LEFT JOIN signings k ON k.application_id = a.application_id
        WHERE s.outcome='completed' AND date(s.showing_at) BETWEEN w.start AND w.cutoff;

        CREATE VIEW eligible_fees AS
        SELECT c.charge_id, CASE WHEN g.is_billback='yes' THEN 'billback' ELSE 'ancillary' END AS category,
               CAST(ROUND(100 * CAST(c.amount AS REAL)) AS INTEGER) AS cents
        FROM charges c JOIN signings k USING(lease_id) JOIN gl_mapping g USING(gl_code)
        CROSS JOIN window w WHERE c.posted_date BETWEEN w.start AND w.cutoff
          AND k.status='executed'
          AND g.include_as_ancillary='yes';
    """)


def check_keys(db):
    """Screen all joins for unexpected gaps, in addition to CSV primary keys."""
    joins = [
        ("posting_events", "listing_id", "listings", []),
        ("applications", "listing_id", "listings", []),
        ("leases", "application_id", "applications", []),
        ("showings", "listing_id", "listings", []),
        ("showings", "application_id", "applications", ["APP999"]),
        ("charges", "lease_id", "leases", []),
        ("charges", "gl_code", "gl_mapping", []),
    ]
    for child, field, parent, expected_orphans in joins:
        query = (f"SELECT DISTINCT c.{field} FROM {child} c LEFT JOIN {parent} p "
                 f"ON c.{field} = p.{field} WHERE c.{field} IS NOT NULL "
                 f"AND p.{field} IS NULL ORDER BY c.{field}")
        equal(f"{child}.{field} orphan IDs", values(db, query), expected_orphans)
    equal("one observation per turn",
          values(db, "SELECT turn_id FROM observations GROUP BY turn_id HAVING COUNT(*) <> 1"), [])
    equal("no dropped turns",
          set(values(db, "SELECT turn_id FROM observations")),
          set(values(db, "SELECT turn_id FROM turnovers WHERE move_out_date BETWEEN ? AND ?", (START, END))))
    equal("new signed leases linked to one eligible turn", sorted(values(db,
          "SELECT lease_id FROM observations WHERE lease_id IS NOT NULL")),
          sorted(values(db, "SELECT lease_id FROM signings")))
    equal("renewal excluded from new leases", values(db, "SELECT lease_id FROM signings WHERE lease_type = 'renewal'"), [])
    ambiguous = [tuple(r) for r in db.execute("""
        SELECT listing_id, turn_id FROM candidate_links WHERE possibilities>1 ORDER BY listing_id, turn_id""")]
    equal("two competing turnover matches left unresolved", ambiguous, [("L008", "T003"), ("L008", "T007")])
    equal("ambiguous application left out of selection sample", values(db, """
        SELECT application_id FROM applications WHERE listing_id NOT IN (SELECT listing_id FROM clear_links)
        ORDER BY application_id"""), ["APP008"])


def recompute(db):
    rows = list(db.execute("SELECT * FROM observations ORDER BY turn_id"))
    signed = list(db.execute("SELECT * FROM signings ORDER BY lease_id"))
    occupancy = list(db.execute("SELECT status FROM occupancy WHERE snapshot_date=? AND in_scope='yes'", (END,)))
    visit_matches = list(db.execute("SELECT * FROM visits WHERE lease_id IS NOT NULL"))
    fees = list(db.execute("SELECT cents, category FROM eligible_fees"))
    leased = [r for r in rows if r["lease_id"]]
    # Each row in the following eight samples is an individual measured turn.
    samples = [
        [days(r["move_out_date"], r["revenue_start_date"] or r["start_date"] or END) for r in rows],
        [days(r["move_out_date"], r["start_date"]) for r in leased],
        [days(r["move_out_date"], r["posted"]) for r in rows if r["posted"]],
        [days(r["posted"], r["start_date"]) for r in leased if r["posted"]],
        [days(r["rent_ready_yes_date"], r["revenue_start_date"] or r["start_date"]) for r in leased if r["rent_ready_yes_date"]],
        [days(r["listing_start_date"], r["first_approval"]) for r in rows if r["listing_start_date"] and r["first_approval"]],
        [days(r["winner_approval"], r["signed_at"]) for r in leased if r["winner_approval"]],
        [days(r["signed_at"], r["start_date"]) for r in leased],
    ]
    scope = [len(rows), len(rows), len(rows), len(leased), len(leased), len(rows), len(leased), len(leased)]
    metrics = [(median(s), len(s), n) for s, n in zip(samples, scope)]
    n_occupied = sum(r["status"] == "occupied" for r in occupancy)
    n_matched = len({r["lease_id"] for r in visit_matches})
    n_executed = sum(r["status"] == "executed" for r in signed)
    metrics.extend([
        (round(100 * n_occupied / len(occupancy), 1), n_occupied, len(occupancy)),
        (len(visit_matches) / n_matched, len(visit_matches), n_matched),
        (sum(r["cents"] for r in fees) / (100 * n_executed), len(fees), n_executed),
    ])
    available_days = [days(r["available_on_date"], r["revenue_start_date"] or r["start_date"])
                      for r in leased if r["available_on_date"]]
    alternatives = {
        "available_on_days": median(available_days),
        "available_on_p25": quantiles(available_days, n=4, method="inclusive")[0],
        "ancillary_excluding_billbacks": sum(r["cents"] for r in fees if r["category"] == "ancillary") / (100 * n_executed),
    }
    faster_quartiles = [quantiles(s, n=4, method="inclusive")[0] if len(s)>1 else s[0] for s in samples]
    return metrics, alternatives, n_occupied / len(occupancy), faster_quartiles


def check_walkthroughs(db, traces):
    posting = db.execute("SELECT * FROM observations WHERE turn_id='T001'").fetchone()
    first, repost = db.execute("""
        SELECT event_id, event_at FROM posting_events
        WHERE listing_id=? AND event_type IN ('publish', 'repost') ORDER BY event_at
    """, (posting["listing_id"],)).fetchall()
    equal("first publish row and elapsed days",
          (first["event_id"], posting["posted"], days(posting["move_out_date"], first["event_at"])),
          ("E001", first["event_at"], 3))
    equal("first post to lease start", days(first["event_at"], posting["start_date"]), 17)
    equal("repost would give a different listing interval",
          (repost["event_id"], days(posting["move_out_date"], repost["event_at"])), ("E003", 6))
    recover = traces["recover_event"]
    equal("posting walkthrough first event", recover["first_publish"]["event_at"], first["event_at"])
    equal("posting walkthrough repost", recover["repost"]["event_at"], repost["event_at"])
    equal("posting walkthrough durations", [recover[k] for k in ("first_post_days", "repost_days", "post_to_start_days")],
          [days(posting["move_out_date"], first["event_at"]), days(posting["move_out_date"], repost["event_at"]),
           days(first["event_at"], posting["start_date"])])
    equal("missing eligible posting by cutoff",
          values(db, "SELECT turn_id FROM observations WHERE posted IS NULL ORDER BY turn_id"), ["T003", "T006"])
    equal("genuinely absent and future-only events remain distinct", values(db, """
        SELECT DISTINCT l.turn_id FROM clear_links l JOIN posting_events p USING(listing_id)
        WHERE p.event_type='publish' AND date(p.event_at)>? ORDER BY l.turn_id""", (END,)), ["T006"])
    equal("retain negative pre-list duration", values(db, """
        SELECT CAST(julianday(date(posted))-julianday(move_out_date) AS INT)
        FROM observations WHERE posted < move_out_date"""), [-1])

    trace = db.execute("""
        SELECT k.application_id, k.signed_at, a.decision_at FROM signings k
        JOIN applications a USING(application_id) WHERE k.lease_id='K002'""").fetchone()
    equal("winning application and approval-to-signing proxy",
          (trace["application_id"], days(trace["decision_at"], trace["signed_at"])), ("APP001", 4))
    equal("hypothetical April 4 send only; this is not a recorded event",
          days(trace["decision_at"], "2026-04-04"), 1)
    proxy = traces["choose_proxy"]
    equal("proxy walkthrough approval and signing", (proxy["approved_at"], proxy["signed_at"]),
          (trace["decision_at"], trace["signed_at"]))
    equal("proxy walkthrough direct interval unavailable",
          (proxy["sent_at"], proxy["direct_days"], proxy["approval_to_sign_days"]), (None, None, 4))
    equal("worked hypothetical interval", proxy["hypothetical_direct_days"], days(trace["decision_at"], proxy["hypothetical_sent_date"]))
    equal("first listing approval differs from the winning application",
          (posting["first_approval"][:10], posting["winner_approval"][:10]), ("2026-03-10", "2026-03-12"))
    for table in ("applications", "leases"):
        columns = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
        equal(f"{table}: no direct send or execution timestamps",
              columns.intersection({"sent_at", "lease_sent_at", "executed_at", "fully_executed_at"}), set())

    equal("exact repeated export row excluded", values(db, "SELECT showing_id FROM repeated_showing"), ["S002"])
    equal("two completed showings match one lease via APP002", [tuple(r) for r in db.execute("""
        SELECT showing_id, application_id, lease_id FROM visits
        WHERE lease_id='K001' ORDER BY showing_id""")],
          [("S001", "APP002", "K001"), ("S002", "APP002", "K001")])
    equal("showings without a signed lease and with an unknown ID", [tuple(r) for r in db.execute("""
        SELECT showing_id, known_app, application_id FROM visits
        WHERE lease_id IS NULL ORDER BY showing_id""")],
          [("S007", "APP005", "APP005"), ("S008", None, "APP999"), ("S010", None, None)])
    counts = db.execute("""
        SELECT COUNT(*), COUNT(lease_id), COUNT(DISTINCT lease_id) FROM visits""").fetchone()
    equal("completed visits, matched visits, distinct matched leases", tuple(counts), (9, 6, 3))
    match = traces["connect_reports"]
    equal("matching walkthrough sample and re-export", (match["showing_ids"], match["repeated_showing_ids"]),
          (["S001", "S002"], ["S002"]))
    equal("matching walkthrough numerator and denominator", (match["matched_showings"], match["distinct_matched_leases"]),
          tuple(counts)[1:])
    equal("signed leases without a matched showing", values(db, """
        SELECT lease_id FROM signings EXCEPT SELECT lease_id FROM visits WHERE lease_id IS NOT NULL"""), ["K004"])
    print("T001: 3 days from move-out to first post and 17 to lease start. Using the repost would give 6 and 14.")
    print("APP001 -> K002: observed approval to signing = 4 days. An assumed April 4 send would give 1 day.")
    print("S001 and S002 -> APP002 -> K001: 2 unique visits for 1 lease. Full matched sample: 6 visits / 3 leases.")


def check_exceptions(db, published):
    """The exception register must account for the raw rows that need attention."""
    queries = {
        "ambiguous_listing": "SELECT DISTINCT listing_id FROM candidate_links WHERE possibilities>1",
        "unresolved_application_turn": "SELECT application_id FROM applications WHERE listing_id NOT IN (SELECT listing_id FROM clear_links)",
        "after_cutoff": "SELECT event_id FROM posting_events, window WHERE date(event_at) > cutoff",
        "repost": "SELECT event_id FROM posting_events, window WHERE event_type='repost' AND date(event_at)<=cutoff",
        "no_publish_at_cutoff": "SELECT turn_id FROM observations WHERE posted IS NULL",
        "prelisted": "SELECT turn_id FROM observations WHERE date(posted)<move_out_date",
        "open_turn": "SELECT turn_id FROM observations WHERE start_date IS NULL",
        "no_signed_lease": "SELECT showing_id FROM visits WHERE known_app IS NOT NULL AND lease_id IS NULL",
        "unmatched_application": "SELECT showing_id FROM visits WHERE known_app IS NULL AND application_id IS NOT NULL",
        "missing_application_id": "SELECT showing_id FROM visits WHERE application_id IS NULL",
        "no_matched_showing": "SELECT lease_id FROM signings EXCEPT SELECT lease_id FROM visits WHERE lease_id IS NOT NULL",
        "duplicate_export_row": "SELECT showing_id FROM repeated_showing",
    }
    expected = sorted((kind, key) for kind, sql in queries.items() for key in values(db, sql))
    actual = sorted((row["kind"], row["record_id"]) for row in published["exceptions"])
    equal("exception register", actual, expected)
    equal("charge categories with the posted credit retained",
          [tuple(r) for r in db.execute("SELECT category, SUM(cents) FROM eligible_fees GROUP BY category ORDER BY category")],
          [("ancillary", 30000), ("billback", 15000)])


def main():
    db = read_exports()
    try:
        build_checks(db)
        check_keys(db)
        metrics, alternatives, occupied_fraction, faster_quartiles = recompute(db)
        published = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
        rows = published["metrics"]
        equal("metric IDs and order", [m["id"] for m in rows], [f"M{i:02}" for i in range(1, 12)])
        for row, (value, eligible, denominator) in zip(rows, metrics):
            for field, expected in (("value", value), ("eligible", eligible), ("denominator", denominator)):
                equal(f"{row['id']}.{field}", row[field], expected)
        for row, p25 in zip(rows, faster_quartiles):
            equal(f"{row['id']}.p25", row["p25"], p25)
        for key, expected in alternatives.items():
            equal(key, published["alternatives"][key], expected)
        equal("direct sent intervals", published["alternatives"]["direct_sent_intervals"], 0)
        equal("direct execution intervals", published["alternatives"]["direct_execution_intervals"], 0)
        check_exceptions(db, published)
        check_walkthroughs(db, published["traces"])
        cells = workbook_values()
        for i, (value, _, _) in enumerate(metrics):
            ref = f"B{i + 8}"
            equal(f"Baseline!{ref}", cells[ref], occupied_fraction if i == 8 else value)
        equal("Baseline!B19 excluding billbacks", cells["B19"], alternatives["ancillary_excluding_billbacks"])
        for i, p25 in enumerate(faster_quartiles):
            equal(f"Baseline!D{i + 8}", cells[f"D{i + 8}"], p25)
    finally:
        db.close()
    print("Passed: 9 CSV identity checks, cross-report matches and exceptions, 11 metrics and populations,")
    print("all 8 faster quartiles, both alternative calculations, and 20 saved Excel formula results.")
    print("This independently checks the saved workbook; it does not run Excel.")


if __name__ == "__main__":
    main()
