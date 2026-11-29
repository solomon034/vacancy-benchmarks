# Leasing Benchmarks

Management wanted an eleven-question leasing baseline and a way to decide what to track next. I investigated the available reports, looked up dates that the listing export did not contain, and delivered a comparison sheet, supporting workbooks and methodology notes. This independent reconstruction uses only fictional records. AI helped prepare its data, workbook and checks.

The distinction that mattered most was whether the date proved the event being measured. An approval and a signature can establish four elapsed days for A04. They cannot tell us when a lease was sent.

[Portfolio case study](https://samuelsvanegas.blogspot.com/2026/11/vacancy-benchmarks.html) · [Excel workbook](leasing-benchmarks.xlsx) · [Metric dictionary](metric-dictionary.md) · [Fictional inputs](data/) · [Verification results](verification.md) · [Independent check](verify.py)

## Eleven questions, at a glance

| Question | Fictional result | Interpretation |
| --- | --- | --- |
| 1. Days without revenue, all turns | 31 days (Lower quartile 23 days · 9 of 9 turns) | Move-in takes priority over lease start. Open turns and future endpoints stop at June 30. |
| 2. Days without revenue, leased turns | 29 days (Lower quartile 28 days · 5 of 9 turns) | Only the next same-unit lease start reached by June 30 counts. T06’s July 12 start is still in the future. |
| 3. Speed to listing | 4 days (Lower quartile 2.5 days · 7 of 9 turns) | A repost or fallback alone cannot establish the first website post. |
| 4. Days on market | 25 days (Lower quartile 24 days · 5 of 9 turns) | Each interval needs both the first website post and a reached lease start. |
| 5. Rent-ready to revenue | 16 days · available to lease start (Lower quartile 14.75 days · 4 of 9 turns paired); 18.5 days · ready flag to lease start (Lower quartile 16.75 days · 4 of 9 turns paired) | Comparison withheld. My delivered definition used Available On. The worksheet used Ready Yes. Both end at the same lease starts. |
| 6. Speed to first applicant selection | 20 days (Lower quartile 17 days · 6 of 9 turns) | The original grouping used property, unit and lease start. Here T01’s first approval is A01; A02 signed. The cycle ID is a demo choice. |
| 7. Speed to lease sent | 4 days · approval to signing (Lower quartile 3 days · 7 of 8 leases) | Comparison withheld. No send timestamp. Gaps over 300 days excluded. |
| 8. Speed to lease executed | 6 days · signed to lease start (Lower quartile 5.5 days · 7 of 8 leases) | Comparison withheld. I described signing to lease start. One sheet used signing to move-in; another used approval to signing. None dates final execution. |
| 9. Occupancy | 72.7% occupied (8 occupied / 11 eligible units · June 30) | Offline inventory is outside this fictional snapshot. |
| 10. Showings to lease signed | 1.00 visits per signed lease (6 matched visits / 6 distinct signed leases) | Track. Unmatched completed visits appear separately in the Notes example. |
| 11. Ancillary charges per lease | $56.00 charged, with billbacks ($336.00 from 7 charges / 6 signed leases); $40.00 charged, without ($240.00 from 4 charges / 6 signed leases); $41.67 recorded paid, with billbacks ($250.00 from 7 charges / 6 signed leases); $33.33 recorded paid, without ($200.00 from 4 charges / 6 signed leases) | Track. All four amounts use charge dates. A paid value on a charge row cannot establish when cash arrived. |

## Trace the records

T03 moved out April 2. First publication E03 was April 7; E04 on April 9 was a repost. For A04, visits S04 and S05 precede receipt of the application and the signature on L03. A06 has a current tenant status without a conversion date or matching signed lease. These records illustrate how a gap affects coverage.

The visits example fixes six unique new leases signed April 1 through June 30. Nine matched completed visits fall in January through June; six fall in April through June. Only the visit window changes. A missing visit does not remove a lease from the denominator. Charges and recorded-paid amounts use the charge date, never an inferred payment date.

## Inputs and keys

- [turns.csv](data/turns.csv) · One turnover per turn ID, its unit, move-out, listing start and the two readiness fields.
- [listing_events.csv](data/listing_events.csv) · One dated website event. Only first_post establishes the original publication.
- [applications.csv](data/applications.csv) · One application per application ID. Current status and dated conversion are separate fields.
- [leases.csv](data/leases.csv) · One lease per lease ID, with signing application, unit, cycle and date fields.
- [showings.csv](data/showings.csv) · One appointment per showing ID. A completed visit can have an unlinked application.
- [inventory.csv](data/inventory.csv) · One unit per snapshot date. Occupied and vacant units are eligible; offline is excluded.
- [charges.csv](data/charges.csv) · One charge row per charge ID, with its lease, charge date, category, charged amount and amount recorded as paid.

## Reproduce

From the project folder, keep the seven CSVs under `data/` and leave the workbook alongside the two scripts. Run with Python 3.11 or later, using the standard library.

```text
python build.py
python verify.py
```

The first command calculates the JSON baseline from the CSVs. The second uses a separate calculation and reads the workbook’s saved values. It checks the supplied June 30, 2025 baseline. Open the workbook to inspect its formulas.

## Limits

The demonstration is not an estimate of company performance. An open turn has elapsed age rather than a completed duration. A future lease start is not an elapsed endpoint. No final execution timestamp, lease-sent timestamp or cash payment date is present. A cohort built from new signatures is not necessarily the same population as every charge or visit recorded that quarter.
