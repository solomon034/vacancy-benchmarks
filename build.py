"""Rebuild results.json from the seven fictional CSVs. Python 3, standard library."""

import csv
import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent
START = "2025-01-01"
QUARTER = "2025-04-01"
CUTOFF = "2025-06-30"


def read_export(name):
    with (ROOT / "data" / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def keyed(rows, field):
    lookup = {row[field]: row for row in rows}
    if len(lookup) != len(rows) or "" in lookup:
        raise ValueError(f"Expected a unique, populated {field}")
    return lookup


def days(start, end):
    if start and end and start <= end:
        return (date.fromisoformat(end) - date.fromisoformat(start)).days
    return None


def quantile(values, fraction):
    """Inclusive percentile. Interpolate between adjacent sorted observations."""
    if not values:
        return None
    values = sorted(values)
    rank = (len(values) - 1) * fraction
    low = int(rank)
    weight = rank - low
    return values[low] + weight * (values[min(low + 1, len(values) - 1)] - values[low])


def duration(rows, column):
    sample = [row[column] for row in rows if row[column] is not None]
    return {"value": quantile(sample, .5), "p25": quantile(sample, .25), "n": len(sample)}


def round2(value):
    return float(value.quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def build():
    turns = read_export("turns")
    events = read_export("listing_events")
    applications = read_export("applications")
    leases = read_export("leases")
    showings = read_export("showings")
    inventory = read_export("inventory")
    charges = read_export("charges")
    for rows, key in [(turns, "turn_id"), (events, "event_id"), (leases, "lease_id"),
                      (showings, "showing_id"), (charges, "charge_id")]:
        keyed(rows, key)
    apps = keyed(applications, "app_id")
    new_leases = [row for row in leases if row["lease_type"] == "new"]
    turn_leases = keyed(new_leases, "turn_id")
    signed = [row for row in new_leases if START <= row["signed_on"] <= CUTOFF]
    quarter_leases = [row for row in signed if row["signed_on"] >= QUARTER]
    cohort = keyed(quarter_leases, "lease_id")
    signers = keyed(quarter_leases, "app_id")

    turn_details = []
    for turn in turns:
        move_out = turn["move_out"]
        if not START <= move_out <= CUTOFF:
            continue
        tid = turn["turn_id"]
        lease = turn_leases.get(tid, {})
        start = lease.get("lease_start", "")
        move_in = lease.get("move_in", "")
        endpoint = move_in or start
        kind = "move_in" if move_in else ("lease_start" if start else "open_at_cutoff")
        elapsed_end = min(endpoint or CUTOFF, CUTOFF)
        next_lease = min(
            (item for item in new_leases if item["unit_id"] == turn["unit_id"]
             and item["lease_start"] >= move_out),
            key=lambda item: (item["lease_start"], item["lease_id"]), default={}
        )
        next_start = next_lease.get("lease_start", "")
        audit = sorted((row for row in events if row["turn_id"] == tid and row["event_date"] <= CUTOFF),
                       key=lambda row: (row["event_date"], row["event_id"]))
        first = next((row for row in audit if row["event_type"] == "first_post"), {})
        post = first.get("event_date", "")
        approvals = sorted((row for row in applications if row["turn_id"] == tid and
                            turn["listing_start"] and turn["listing_start"] <= row["approved"] <= CUTOFF),
                           key=lambda row: (row["approved"], row["app_id"]))
        selected = approvals[0] if approvals else {}
        reached = bool(start and start <= CUTOFF)
        available_days = days(turn["available_on"], start) if reached else None
        ready_days = days(turn["ready_yes"], start) if reached else None
        paired = available_days is not None and ready_days is not None
        turn_details.append({
            **turn, "lease_id": lease.get("lease_id", ""), "signer_app_id": lease.get("app_id", ""),
            "lease_start": start, "move_in": move_in, "recorded_endpoint": endpoint,
            "endpoint_source": kind, "future_endpoint": bool(endpoint and endpoint > CUTOFF),
            "elapsed_endpoint": elapsed_end, "m1_days": days(move_out, elapsed_end),
            "next_lease_id": next_lease.get("lease_id", ""), "next_lease_start": next_start,
            "m2_days": days(move_out, next_start) if next_start <= CUTOFF else None,
            "first_post": post, "first_post_event_id": first.get("event_id", ""),
            "reposts": [row for row in audit if row["event_type"] == "repost"],
            "m3_days": days(move_out, post), "m4_days": days(post, start) if reached else None,
            "m5_available_days": available_days if paired else None,
            "m5_ready_days": ready_days if paired else None,
            "first_approval": selected.get("approved", ""), "first_approved_app_id": selected.get("app_id", ""),
            "m6_days": days(turn["listing_start"], selected.get("approved", ""))
        })

    lease_details = []
    for lease in signed:
        app = apps[lease["app_id"]]
        if app["turn_id"] != lease["turn_id"]:
            raise ValueError(f"Signer and lease refer to different turns: {lease['lease_id']}")
        gap = days(app["approved"], lease["signed_on"])
        lease_details.append({
            **lease, "approved": app["approved"], "approval_to_signing_raw": gap,
            "m7_days": gap if gap is not None and gap <= 300 else None,
            "m7_status": "missing or reversed dates" if gap is None else (
                "over 300 days" if gap > 300 else "included"),
            "m8_days": days(lease["signed_on"], lease["lease_start"]) if lease["lease_start"] <= CUTOFF else None
        })

    def visit_window(begin):
        detail = []
        for visit in showings:
            if not begin <= visit["showing_date"] <= CUTOFF:
                continue
            lease = signers.get(visit["app_id"], {})
            if visit["status"] != "completed":
                reason = "not completed"
            elif not visit["app_id"]:
                reason = "missing application ID"
            elif not lease:
                reason = "no signed lease in cohort for application"
            elif visit["turn_id"] != lease["turn_id"]:
                reason = "different listing cycle"
            elif visit["showing_date"] > lease["signed_on"]:
                reason = "after signing"
            else:
                reason = "included"
            detail.append({**visit, "matched_lease_id": lease.get("lease_id", ""), "reason": reason})
        counted = [row for row in detail if row["reason"] == "included"]
        incomplete = [row["showing_id"] for row in detail if row["status"] != "completed"]
        unmatched = [row["showing_id"] for row in detail if row["reason"] != "included" and row["status"] == "completed"]
        counts = {lid: sum(row["matched_lease_id"] == lid for row in counted) for lid in cohort}
        return {"start": begin, "end": CUTOFF, "lease_ids": list(cohort), "denominator": len(cohort),
                "n": len(counted), "ratio": len(counted) / len(cohort) if cohort else None, "visits_by_lease": counts,
                "included_ids": [row["showing_id"] for row in counted], "unmatched_ids": unmatched,
                "not_completed_ids": incomplete, "rows": detail}

    mixed = visit_window(START)
    aligned = visit_window(QUARTER)
    charge_details = []
    for charge in charges:
        in_period = QUARTER <= charge["charge_date"] <= CUTOFF
        reason = ("outside charge window" if not in_period else
                  "lease outside signed cohort" if charge["lease_id"] not in cohort else "included")
        charge_details.append({**charge, "reason": reason})
    money = {}
    eligible_charges = [row for row in charge_details if row["reason"] == "included"]
    for field in ("charged", "paid"):
        for subset in ("all", "ex_billbacks"):
            selected = [row for row in eligible_charges if subset == "all" or row["category"] != "billback"]
            total = sum((Decimal(row[field]) for row in selected), Decimal(0))
            money[f"{field}_{subset}"] = {
                "total": round2(total), "value": round2(total / len(cohort)) if cohort else None, "n": len(cohort),
                "p25": None, "charge_ids": [row["charge_id"] for row in selected]
            }

    snap = [row for row in inventory if row["snapshot_date"] == CUTOFF]
    keyed(snap, "unit_id")
    eligible_units = [row for row in snap if row["status"] in ("occupied", "vacant")]
    occupied = sum(row["status"] == "occupied" for row in eligible_units)
    metrics = []

    def add(label, population, unit, denominator, stats, comparison=None, series=None):
        metrics.append({"id": len(metrics) + 1, "label": label, "population": population,
                        "unit": unit, "denominator": denominator, **stats,
                        "comparison": comparison, "series": series or {}})

    def turn_metric(label, population, field):
        add(label, population, "days", len(turn_details), duration(turn_details, field))

    turn_metric("Days without revenue, all turns", "Move-out dates in the six-month window. Stop at cutoff.", "m1_days")
    turn_metric("Days without revenue, leased turns", "Move-out to the next new lease start reached for that unit.", "m2_days")
    turn_metric("Speed to listing", "Move-out to first documented website post.", "m3_days")
    turn_metric("Days on market", "First documented website post to a lease start reached by cutoff.", "m4_days")
    paired = {"ready_yes": duration(turn_details, "m5_ready_days"),
              "available_on": duration(turn_details, "m5_available_days")}
    add("Rent-ready to revenue", "Two possible starts on the same turns. Both end at lease start.",
        "days", len(turn_details), paired["ready_yes"], series=paired)
    turn_metric("Speed to first applicant selection", "Listing start to earliest recorded approval on that cycle.", "m6_days")
    add("Approval to signing", "New signed leases. Include the signer's approval-to-signing gap from 0 to 300 days.",
        "days", len(signed), duration(lease_details, "m7_days"))
    add("Signed to lease start", "New signed leases with a start reached by cutoff.",
        "days", len(signed), duration(lease_details, "m8_days"))
    add("Occupancy", "Occupied units divided by occupied and vacant units on the cutoff date.",
        "%", len(eligible_units), {"value": round2(Decimal(100 * occupied) / len(eligible_units)) if eligible_units else None,
                                   "p25": None, "n": occupied})
    add("Showings per signed lease", "Completed visits matched to new leases signed in the quarter.",
        "showings/lease", len(cohort), {"value": aligned["ratio"], "p25": None, "n": aligned["n"]}, "Track")
    add("Ancillary charges per lease", "Charge dates in the quarter, restricted to the same new signed leases.",
        "USD/lease", len(cohort), {"value": money["charged_all"]["value"], "p25": None, "n": len(eligible_charges)},
        "Track", series=money)

    timelines = []
    for aid in ("A04", "A06"):
        app = apps[aid]
        visits = sorted((row for row in showings if row["app_id"] == aid and row["status"] == "completed"),
                        key=lambda row: row["showing_date"])
        lease = next((row for row in signed if row["app_id"] == aid), {})
        timeline = [{"event": "Completed showing", "date": row["showing_date"], "source_id": row["showing_id"]}
                    for row in visits]
        timeline.extend([
            {"event": "Application received", "date": app["received"], "source_id": aid},
            {"event": "Approval recorded", "date": app["approved"], "source_id": aid},
            {"event": "Lease signed", "date": lease.get("signed_on", ""), "source_id": lease.get("lease_id", "")},
            {"event": "Conversion recorded", "date": app["converted_on"], "source_id": aid}
        ])
        timelines.append({"app_id": aid, "turn_id": app["turn_id"], "status": app["status"],
                          "lease_id": lease.get("lease_id", ""), "events": timeline})

    return {"periods": {"start": START, "quarter_start": QUARTER, "cutoff": CUTOFF},
            "metrics": metrics, "details": {"turns": turn_details, "applications": applications,
            "leases": lease_details, "showings": showings, "occupancy": snap, "charges": charge_details,
            "timelines": timelines, "windows": {"mixed": mixed, "aligned": aligned}}}


if __name__ == "__main__":
    result = build()
    (ROOT / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for metric in result["metrics"]:
        displayed = "n/a" if metric["value"] is None else f"{metric['value']:g}"
        print(f"{metric['id']:>2}  {metric['label']:<37} {displayed:>7} {metric['unit']}")
