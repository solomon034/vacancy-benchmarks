# Metric dictionary

All records, current results and comparison figures are fictional. The reporting window is 2026-03-01 through 2026-05-31 inclusive. Timestamped events use UTC calendar dates. A same-day interval is zero. A missing event produces no interval. The median is the middle value. The faster quartile (P25) is the inclusive 25th percentile, interpolated between adjacent sorted durations. P25 describes the faster end of these durations. It is not calculated for proportions or money.

Comparisons are illustrative. Agree on event definitions, eligible population and reporting period before drawing a performance conclusion.

## M01 · Days without revenue, all turns

One turnover in the reporting cohort. Match the turn and its next eligible lease. Use the documented revenue start when available, a disclosed lease-start proxy where needed, and elapsed days to the cutoff for an open turn.

**In this example.** 19 days (7 of 7 turns). Documented revenue date where available, otherwise lease-start proxy. Includes elapsed open turns.

**Comparability.** This mixes completed intervals and unfinished ages. An external comparison needs the same endpoint hierarchy and handling of open turns.

## M02 · Days without revenue, leased turns

One leased turn. Match the move-out and next lease start for the same unit and vacancy cycle. Keep renewals separate. Use elapsed calendar days from move-out to start.

**In this example.** 19 days (4 of 7 turns). Move-out to next lease start for that unit and turn. A lease start can differ from revenue start.

**Comparability.** The historical endpoint was lease start. It stands in for first revenue if the intended definition is financial.

## M03 · Speed to listing

One turn with an observed first public post. Find the listing cycle for the unit and turn. Follow the listing ID to its first website publish by cutoff. Subtract move-out. Flag a pre-listing and keep its signed interval. A repost does not replace the original event.

**In this example.** 3 days (5 of 7 turns). Same first-post rule as the example comparison; limited to observed first posts. Negative days mean pre-listing.

**Comparability.** Comparable to an illustrative target with the same first-post and pre-listing rules. Missing or ambiguous matches reduce coverage.

## M04 · Days on market

One leased turn with an observed first post. Subtract the first public posting date from the matched lease start. Include only records with both events.

**In this example.** 15 days (3 of 4 leased turns). First website post to lease start. Comparison depends on the endpoint and posting coverage.

**Comparability.** An external benchmark ending at lease signing or removal of the listing measures a different interval.

## M05 · Rent-ready to revenue

One leased turn with both eligible dates. Compare the rent-ready field and the alternative availability field using the same revenue-endpoint rule. The workbook shows both calculations.

**In this example.** 13.5 days (4 of 4 leased turns). Definition to resolve: assumes rent-ready-yes to documented revenue, otherwise lease start. Available-on is an alternative.

**Comparability.** Definition to resolve. The delivery notes and a workbook formula referred to different fields. Neither should silently become the official start.

## M06 · Speed to first applicant selection

One matched listing cycle with a dated approval. Use the listing cycle start and the earliest approved application tied to that listing ID. A different application may go on to sign.

**In this example.** 9 days (5 of 7 turns). Listing-cycle start to earliest approved application. Ambiguous cycles are set aside.

**Comparability.** Selection is represented by an approval. A different selection milestone or listing population changes the comparison.

## M07 · Speed to lease sent

One signed new lease paired with its own approved application. Subtract the winning application's approval date from the signing date. My original approval-to-signing calculation excluded gaps over 300 days. All four fictional gaps are between 2 and 4 days, so applying that rule here would exclude none.

**In this example.** 2 days (4 of 4 leased turns). Approval to signing for the signing application. No sent event; the requested interval remains unknown.

**Comparability.** The send time is unknown. To measure approval to send, record lease_sent_at on the same lease version.

## M08 · Speed to lease executed

One qualifying signed lease. Subtract its signing date from its start date. The interval shown is signed to lease start.

**In this example.** 6.5 days (4 of 4 leased turns). Signed to lease start. Final execution timestamp unavailable; the intended interval remains unknown.

**Comparability.** Execution status does not establish the time of the final signature. Define execution and capture the corresponding timestamp.

## M09 · Occupancy rate

One eligible unit on the reporting date. Divide occupied in-scope units by all in-scope units, including eligible vacancies. Identify offline or otherwise excluded inventory.

**In this example.** 57.1% (4 of 7 in-scope units). Same snapshot and rentable-unit definition as the fictional comparison; offline unit excluded.

**Comparability.** Direct under the same snapshot date, occupancy and inventory rules.

## M10 · Showings per signed lease

Visits in the numerator; signed leases in the denominator. Use completed appointments. Collapse identical rows with the same showing ID, retain distinct visits, and match to eligible signed leases using rental application ID. Keep unmatched visits and leases visible.

**In this example.** 2 showings/lease (6 matched showings / 3 matched signed leases). Counts completed showings on the signing applications. Unmatched and unsigned applications are reported separately.

**Comparability.** Comparable only when the matched population, time window, outcome and denominator are the same.

## M11 · Ancillary charges per lease

Posted charge lines in the numerator; executed leases in the denominator. Map each charge to its general ledger classification. Retain eligible credits and calculate with and without billbacks using the same lease cohort and reporting window.

**In this example.** $112.50 / $75.00 (9 charge entries / 4 executed leases). Posted charges with / without billbacks. Actual payment receipts and execution dates are unavailable.

**Comparability.** This is a charges measure. A comparison to payments or recognized revenue requires an agreed accounting basis.

## Which turns feed the summary?

| Turn | All turns: calendar days | Evidence for the endpoint | Leased turns: move-out to lease start |
| --- | ---: | --- | ---: |
| T001 | 22 | documented revenue | 20 |
| T002 | 14 | lease-start proxy | 14 |
| T003 | 22 | documented revenue | 21 |
| T004 | 18 | lease-start proxy | 18 |
| T005 | 19 | open at cutoff | Open |
| T006 | 7 | open at cutoff | Open |
| T007 | 30 | open at cutoff | Open |

## Source grain and matching

The listing export has no turn ID. In the fictional matching rule, the unit IDs must agree and the listing cycle must start between seven days before move-out and the turn end, inclusive. The cutoff caps an open turn. If two windows fit, neither match is used. L008 fits T003 and T007 and appears on the exceptions sheet. This seven-day window is a demo assumption.

Applications link to a listing by ID. A new lease links through its signing application to a listing and a turn; the lease unit must agree. U001 appears on two separate turns. An exact repeated showing ID is counted once; conflicting rows with the same ID stop the build. Missing application IDs and unknown application references remain visible.

M10 uses completed showings matched to signed new leases in the reporting window. M11 uses new leases signed in the window and marked executed on May 31. The precise date of execution is unknown. Filter charge posting dates to the same period, exclude rent, and use the same four leases in both variants. Billbacks are costs charged back to a resident. A GL code is an accounting category.

- [turnovers.csv](data/turnovers.csv) · One turn per move-out, with unit ID and two readiness dates.
- [listings.csv](data/listings.csv) · One listing cycle. Use the unit and event dates to resolve the vacancy cycle; a unit can turn more than once.
- [posting_events.csv](data/posting_events.csv) · One timestamped action on a listing. A repost is a separate event.
- [applications.csv](data/applications.csv) · One application ID with its listing, decision and available decision time.
- [leases.csv](data/leases.csv) · One lease ID with unit, application when available, new or renewal flag, status, signing time and start date.
- [showings.csv](data/showings.csv) · One exported appointment row with its outcome, listing, and the rental application ID when available. A showing ID can repeat in an export.
- [occupancy.csv](data/occupancy.csv) · One unit at the reporting snapshot, including its in-scope flag and occupancy status.
- [charges.csv](data/charges.csv) · One posted charge or credit, linked to a lease and a general ledger code.
- [gl_mapping.csv](data/gl_mapping.csv) · One ledger code and its classification as rent, an ancillary charge or a billback.

## Proposed fields for the next reporting cycle

- **First website post.** Website publishing history. When did this listing first become visible? Retain the original publication time and record each repost separately.
- **Rent-ready.** Turnover sign-off. Who confirmed the home was ready for a tenant, and on what date? Keep the advertised availability date separately.
- **Applicant selected.** Application decision history. When did the team select an applicant for this listing? Keep the listing ID and decision time.
- **Lease sent.** Lease delivery history. How long after approval was the lease actually sent? Link delivery time to the application and lease version.
- **Fully executed.** Signature completion history. When did the last required party sign? Capture that event alongside the first signature.
- **Lease start.** Lease history. When did the new agreement take effect for this unit and turn?
- **Revenue start.** Rent ledger. When did rent begin for this lease? Record the start of rent separately from the lease start and the first payment.
