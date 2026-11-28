"""Rebuild the public benchmark table from the fictional CSVs, using Python 3.9+."""

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
START = date(2026, 3, 1)
CUTOFF = date(2026, 5, 31)


def read_table(name, key, repeat_log=None):
    with (ROOT / "data" / (name + ".csv")).open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    indexed = {}
    for row in rows:
        identifier = row[key]
        if not identifier:
            raise ValueError(f"{name}: missing {key}")
        if identifier in indexed:
            if repeat_log is None or indexed[identifier] != row:
                raise ValueError(f"{name}: duplicate or conflicting {key} {identifier}")
            repeat_log.append(identifier)
        else:
            indexed[identifier] = row
    return indexed


def day(value):
    # All datetime strings in the exports are UTC. Elapsed days use calendar dates.
    return date.fromisoformat(value[:10]) if value else None


def gap(start, end):
    return (end - start).days if start is not None and end is not None else None


def in_period(value):
    return value is not None and START <= value <= CUTOFF


def lower_quartile(values):
    """Inclusive 25th percentile, interpolated at (n - 1) / 4."""
    ordered = sorted(values)
    index, remainder = divmod(len(ordered) - 1, 4)
    if not remainder:
        return ordered[index]
    return ordered[index] + remainder / 4 * (ordered[index + 1] - ordered[index])


def calculate():
    turns = read_table("turnovers", "turn_id")
    listings = read_table("listings", "listing_id")
    events = read_table("posting_events", "event_id")
    applications = read_table("applications", "application_id")
    leases = read_table("leases", "lease_id")
    repeated_showings = []
    showings = read_table("showings", "showing_id", repeated_showings)
    snapshot = read_table("occupancy", "unit_id")
    charges = read_table("charges", "charge_id")
    gl = read_table("gl_mapping", "gl_code")
    exceptions = []

    def flag(kind, record_id, note):
        exceptions.append(dict(kind=kind, record_id=record_id, note=note))

    # The listing export has no turn ID. Use the date and unit from each
    # independent report. Never choose a turn by row order when windows overlap.
    turn_for_listing = {}
    cycle_for_turn = {}
    listing_matches = []
    for key, listing in listings.items():
        start = day(listing["listing_start_date"])
        candidates = [tid for tid, turn in turns.items()
                      if turn["unit_id"] == listing["unit_id"] and start <= CUTOFF and
                      day(turn["move_out_date"]) - timedelta(days=7) <= start <= (day(turn["turn_end_date"]) or CUTOFF)]
        listing_matches.append(dict(listing_id=key, candidate_turns=candidates))
        if len(candidates) != 1:
            flag("ambiguous_listing" if candidates else "unmatched_listing", key,
                 "Turn candidates: " + (", ".join(candidates) or "none") + ". Excluded from turn-based results.")
            continue
        tid = candidates[0]
        if tid in cycle_for_turn:
            raise ValueError(f"More than one resolved listing cycle for {tid}; review cycles before combining.")
        turn_for_listing[key] = tid
        cycle_for_turn[tid] = key
    for row in applications.values():
        if row["listing_id"] not in listings:
            raise ValueError(f"Application has no listing: {row['application_id']}")

    posts = defaultdict(list)
    for eid, row in events.items():
        if row["listing_id"] not in listings:
            raise ValueError(f"Unknown listing for website event: {eid}")
        turn = turn_for_listing.get(row["listing_id"])
        if turn is None:
            continue
        when = day(row["event_at"])
        if when > CUTOFF:
            flag("after_cutoff", eid, f"{turn}: event occurred after the reporting date.")
        elif row["event_type"] == "publish":
            posts[turn].append(when)
        elif row["event_type"] == "repost":
            flag("repost", eid, f"{turn}: a repost does not start a new marketing period.")

    approvals = defaultdict(list)
    for app in applications.values():
        when = day(app["decision_at"])
        if app["decision"] == "approved" and when is not None and when <= CUTOFF:
            tid = turn_for_listing.get(app["listing_id"])
            if tid:
                approvals[tid].append(when)
            else:
                flag("unresolved_application_turn", app["application_id"], "Listing has no unique turn match.")

    # A lease must lead back to the same unit through its actual application and
    # listing. A repeated unit ID alone cannot identify which turnover it closed.
    signed = {}
    executed = {}
    starts = defaultdict(list)
    for lid, lease in leases.items():
        signed_date = day(lease["signed_at"])
        if lease["lease_type"] != "new" or signed_date is None or signed_date > CUTOFF:
            continue
        app = applications[lease["application_id"]]
        listing = listings[app["listing_id"]]
        tid = turn_for_listing.get(listing["listing_id"])
        if listing["unit_id"] != lease["unit_id"]:
            raise ValueError(f"Lease and listing units disagree: {lid}")
        if in_period(signed_date):
            signed[lid] = lease
            if lease["status"] == "executed":  # status in the May 31 export
                executed[lid] = lease
        if tid is None:
            flag("unresolved_lease_turn", lid, "Keep signed lease in the lease cohort, exclude from turn intervals.")
            continue
        started = day(lease["start_date"])
        moved = day(turns[tid]["move_out_date"])
        if lease["status"] == "executed" and started is not None and moved <= started <= CUTOFF:
            starts[tid].append((started, lid))

    intervals = []
    for tid, turn in turns.items():
        moved = day(turn["move_out_date"])
        if not in_period(moved):
            continue
        started, lid = min(starts[tid], default=(None, None))
        published = min(posts[tid], default=None)
        approved = min(approvals[tid], default=None)
        if published is None:
            flag("no_publish_at_cutoff", tid, "Excluded from posting-dependent intervals. No first publish at the cutoff.")
        elif published < moved:
            flag("prelisted", tid, "First website post preceded move-out. Retain the signed day difference.")
        if started is None:
            flag("open_turn", tid, "Elapsed days through May 31; no completed move-out-to-start interval.")
        lease = leases[lid] if lid else None
        actual_revenue = day(lease["revenue_start_date"]) if lease else None
        if actual_revenue and actual_revenue > CUTOFF:
            raise ValueError(f"Future revenue date on {lid}; classify separately before using as an endpoint.")
        revenue_endpoint = actual_revenue or started
        cycle = listings[cycle_for_turn[tid]] if tid in cycle_for_turn else None
        list_start = day(cycle["listing_start_date"]) if cycle else None
        signed_day = day(lease["signed_at"]) if lease else None
        selected_app = applications[lease["application_id"]] if lease else None
        signer_approved = day(selected_app["decision_at"]) if selected_app and selected_app["decision"] == "approved" else None
        if signer_approved and signer_approved > signed_day:
            raise ValueError(f"Approval follows signature: {lid}")

        intervals.append(dict(
            turn_id=tid, unit_id=turn["unit_id"], lease_id=lid,
            listing_id=cycle["listing_id"] if cycle else None,
            endpoint_source="documented revenue" if actual_revenue else ("lease-start proxy" if started else "open at cutoff"),
            all_days=gap(moved, revenue_endpoint or CUTOFF), leased_days=gap(moved, started),
            listing_days=gap(moved, published), market_days=gap(published, started),
            ready_yes_days=gap(day(turn["rent_ready_yes_date"]), revenue_endpoint),
            available_on_days=gap(day(turn["available_on_date"]), revenue_endpoint),
            selection_days=gap(list_start, approved), approval_to_sign_days=gap(signer_approved, signed_day),
            signed_to_start_days=gap(signed_day, started),
        ))

    by_signed_app = {lease["application_id"]: lid for lid, lease in signed.items()}
    if len(by_signed_app) != len(signed):
        raise ValueError("One application maps to multiple eligible signed leases; review the join.")
    matched = []
    matched_leases = set()
    showing_decisions = []
    for sid in repeated_showings:
        flag("duplicate_export_row", sid, "The same appointment ID and all fields repeat. Count once.")
    for sid, showing in showings.items():
        if not in_period(day(showing["showing_at"])):
            continue
        aid = showing["application_id"]
        lid = by_signed_app.get(aid)
        if showing["outcome"] != "completed":
            result = "not_completed"
            lid = None
        elif not aid:
            result = "missing_application_id"
            flag(result, sid, "Completed showing lacks an application ID; no inferred match.")
        elif aid in applications and showing["listing_id"] != applications[aid]["listing_id"]:
            result = "listing_conflict"
            lid = None
            flag(result, sid, "Showing and application disagree on listing; set aside for review.")
        elif lid is not None:
            matched.append(sid)
            matched_leases.add(lid)
            result = "matched"
        elif aid not in applications:
            result = "unmatched_application"
            flag(result, sid, f"Application {aid} is missing from the application export.")
        else:
            result = "no_signed_lease"
            flag(result, sid, f"Application {aid} exists but has no eligible signed lease.")
        showing_decisions.append(dict(showing_id=sid, application_id=aid, lease_id=lid, outcome=result))
    for lid in sorted(set(signed) - matched_leases):
        flag("no_matched_showing", lid, "Signed lease has no matched completed showing; excluded from the matched ratio.")

    ancillary = Decimal("0")
    billbacks = Decimal("0")
    charge_count = 0
    for row in charges.values():
        lid = row["lease_id"]
        if lid not in leases:
            raise ValueError(f"Unknown lease on charge: {row['charge_id']}")
        mapping = gl[row["gl_code"]]
        if lid in executed and in_period(day(row["posted_date"])) and mapping["include_as_ancillary"] == "yes":
            amount = Decimal(row["amount"])
            if mapping["is_billback"] == "no":
                ancillary += amount
            else:
                billbacks += amount
            charge_count += 1
    in_scope = [u for u in snapshot.values() if day(u["snapshot_date"]) == CUTOFF and u["in_scope"] == "yes"]
    occupied = sum(u["status"] == "occupied" for u in in_scope)
    closed_count = sum(row["lease_id"] is not None for row in intervals)
    turn_count = len(intervals)
    metrics = []

    def record(question, value, unit, current, comparison, coverage, interpretation, eligible, denominator, p25=None):
        metrics.append(dict(id=f"M{len(metrics)+1:02}", question=question, value=value, unit=unit,
                            current=current, comparison=comparison, coverage=coverage,
                            interpretation=interpretation, eligible=eligible, denominator=denominator, p25=p25))

    def duration(question, key, reference, denominator, base, note):
        values = [r[key] for r in intervals if r[key] is not None]
        value = median(values) if values else None
        current = f"{value:g} days" if value is not None else "Unknown"
        record(question, value, "days", current, reference, f"{len(values)} of {denominator} {base}", note,
               len(values), denominator, lower_quartile(values) if values else None)

    duration("Days without revenue, all turns", "all_days", "21.5 days", turn_count, "turns",
             "Documented revenue date where available, otherwise lease-start proxy. Includes elapsed open turns.")
    duration("Days without revenue, leased turns", "leased_days", "18 days", turn_count, "turns",
             "Move-out to next lease start for that unit and turn. A lease start can differ from revenue start.")
    duration("Speed to listing", "listing_days", "4 days", turn_count, "turns",
             "Same first-post rule as the example comparison; limited to observed first posts. Negative days mean pre-listing.")
    duration("Days on market", "market_days", "18 days", closed_count, "leased turns",
             "First website post to lease start. Comparison depends on the endpoint and posting coverage.")
    duration("Rent-ready to revenue", "ready_yes_days", "Withheld", closed_count, "leased turns",
             "Definition to resolve: assumes rent-ready-yes to documented revenue, otherwise lease start. Available-on is an alternative.")
    duration("Speed to first applicant selection", "selection_days", "9 days", turn_count, "turns",
             "Listing-cycle start to earliest approved application. Ambiguous cycles are set aside.")
    duration("Speed to lease sent", "approval_to_sign_days", "Withheld", closed_count, "leased turns",
             "Approval to signing for the signing application. No sent event; the requested interval remains unknown.")
    duration("Speed to lease executed", "signed_to_start_days", "Withheld", closed_count, "leased turns",
             "Signed to lease start. Final execution timestamp unavailable; the intended interval remains unknown.")
    occupancy = round(100 * occupied / len(in_scope), 1)
    record("Occupancy rate", occupancy, "%", f"{occupancy}%", "80%", f"{occupied} of {len(in_scope)} in-scope units",
           "Same snapshot and rentable-unit definition as the fictional comparison; offline unit excluded.", occupied, len(in_scope))
    per_lease = len(matched) / len(matched_leases)
    record("Showings per signed lease", per_lease, "showings/lease", f"{per_lease:g} showings/lease", "2.5 showings/lease",
           f"{len(matched)} matched showings / {len(matched_leases)} matched signed leases",
           "Counts completed showings on the signing applications. Unmatched and unsigned applications are reported separately.",
           len(matched), len(matched_leases))
    with_bills = (ancillary + billbacks) / len(executed)
    without_bills = ancillary / len(executed)
    record("Ancillary charges per lease", float(with_bills), "USD/lease",
           f"${with_bills:,.2f} / ${without_bills:,.2f}", "$100 / $70",
           f"{charge_count} charge entries / {len(executed)} executed leases",
           "Posted charges with / without billbacks. Actual payment receipts and execution dates are unavailable.",
           charge_count, len(executed))

    # Pick actual records for the three article walkthroughs. These examples
    # expose the dates and identifiers used above; they do not set the results.
    example_turn = turns["T001"]
    first_post = min((r for r in events.values() if r["listing_id"] == "L001" and r["event_type"] == "publish"),
                     key=lambda r: r["event_at"])
    repost = min((r for r in events.values() if r["listing_id"] == "L001" and r["event_type"] == "repost"),
                 key=lambda r: r["event_at"])
    example_lease = signed["K002"]
    example_app = applications[example_lease["application_id"]]
    showing_lease = signed["K001"]
    example_showings = [r["showing_id"] for r in showing_decisions if r["lease_id"] == showing_lease["lease_id"]]
    traces = dict(
        recover_event=dict(turn_id=example_turn["turn_id"], unit_id=example_turn["unit_id"],
                           listing_id=first_post["listing_id"], move_out=example_turn["move_out_date"],
                           first_publish=first_post, repost=repost,
                           first_post_days=gap(day(example_turn["move_out_date"]), day(first_post["event_at"])),
                           repost_days=gap(day(example_turn["move_out_date"]), day(repost["event_at"])),
                           post_to_start_days=gap(day(first_post["event_at"]), day(showing_lease["start_date"]))),
        choose_proxy=dict(lease_id=example_lease["lease_id"], application_id=example_app["application_id"],
                          approved_at=example_app["decision_at"], signed_at=example_lease["signed_at"],
                          approval_to_sign_days=gap(day(example_app["decision_at"]), day(example_lease["signed_at"])),
                          sent_at=None, direct_days=None, hypothetical_sent_date="2026-04-04",
                          hypothetical_direct_days=gap(day(example_app["decision_at"]), date(2026, 4, 4))),
        connect_reports=dict(lease_id=showing_lease["lease_id"], application_id=showing_lease["application_id"],
                             showing_ids=example_showings, matched_showings=len(matched),
                             distinct_matched_leases=len(matched_leases), all_signed_leases=len(signed),
                             repeated_showing_ids=repeated_showings,
                             unmatched_leases=sorted(set(signed) - matched_leases),
                             unmatched=[r for r in showing_decisions if r["outcome"] not in ("matched","not_completed")]),
    )
    return dict(period_start=START.isoformat(), cutoff=CUTOFF.isoformat(), metrics=metrics, intervals=intervals, traces=traces,
                alternatives=dict(available_on_days=median(r["available_on_days"] for r in intervals if r["available_on_days"] is not None),
                                  available_on_p25=lower_quartile([r["available_on_days"] for r in intervals if r["available_on_days"] is not None]),
                                  ancillary_excluding_billbacks=float(without_bills),
                                  direct_sent_intervals=0, direct_execution_intervals=0),
                charges=dict(ancillary=float(ancillary), billbacks=float(billbacks), with_billbacks=float(ancillary+billbacks),
                             executed_lease_ids=sorted(executed)),
                listing_matches=listing_matches, showing_matches=showing_decisions, exceptions=exceptions)


if __name__ == "__main__":
    result = calculate()
    (ROOT / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for metric in result["metrics"]:
        print(f"{metric['id']}  {metric['question']}: {metric['current']} ({metric['coverage']})")
