# How I Built Leasing Benchmarks From Incomplete Records

Management asked me to fill in our results beside 11 industry benchmarks. The dates I needed lived in different systems. I had to match records for the same vacancy and decide which events actually answered each question.

I delivered the comparison sheet, supporting Excel workbooks and a note explaining my calculations. The records and comparisons below are fictional. AI helped prepare the independent example records, workbook and checks. The company figures and original reports are private.

[Read the portfolio case study](https://samuelsvanegas.blogspot.com/2026/11/vacancy-benchmarks.html)

## The fictional comparison sheet

2026-03-01 through 2026-05-31, inclusive. The first eight rows give the median and the lower (faster) quartile in calendar days. For open turns, those days are elapsed so far. Illustrative day comparisons apply to the median. A blank comparison or “Withheld” means the records could not support the intended comparison. All comparison figures here are invented.

| Management question | Fictional result | Faster quartile (P25) | Illustrative comparison | Coverage and interpretation |
| --- | --- | --- | --- | --- |
| Days without revenue, all turns | 19 days | 16 days | 21.5 days | 7 of 7 turns. Two documented revenue starts, two lease-start proxies and three open turns aged to May 31. An external comparison needs the same mix. |
| Days without revenue, leased turns | 19 days | 17 days | 18 days | 4 of 7 turns. Move-out to next lease start for that unit and turn. A lease start can differ from revenue start. |
| Speed to listing | 3 days | 3 days | 4 days | 5 of 7 turns. Same first-post rule as the example comparison; limited to observed first posts. Negative days mean pre-listing. |
| Days on market | 15 days | 14.5 days | 18 days | 3 of 4 leased turns. First website post to lease start. Comparison depends on the endpoint and posting coverage. |
| Rent-ready to revenue | 13.5 days | 12 days | Withheld | 4 of 4 leased turns. Rent-ready sign-off gives 13.5 days; using the available-on date gives 14.5. The readiness definition needs agreement. |
| Speed to first applicant selection | 9 days | 9 days | 9 days | 5 of 7 turns. Listing-cycle start to earliest approved application. Ambiguous cycles are set aside. |
| Speed to lease sent | 2 days · approval to signing | 2 days |  | 4 of 4 leased turns. Approval to signing for the signing application. No sent event; the requested interval remains unknown. |
| Speed to lease executed | 6.5 days · signed to lease start | 5 days |  | 4 of 4 leased turns. Signed to lease start. Final execution timestamp unavailable; the intended interval remains unknown. |
| Occupancy rate | 57.1% | n/a | 80% | 4 of 7 in-scope units. Same snapshot and rentable-unit definition as the fictional comparison; offline unit excluded. |
| Showings per signed lease | 2 showings/lease | n/a | 2.5 showings/lease | 6 matched showings / 3 matched signed leases. Matched population only. One other signed lease had no matched completed showing. A repeated visit ID counts once. |
| Ancillary charges per lease | $112.50 / $75.00 | n/a | $100 / $70 | 9 charge entries / 4 executed leases. With billbacks / without billbacks. Posted charges net of credits, divided by four executed-status leases. Cash received is unknown. |

[Open the Excel comparison sheet](leasing-benchmarks.xlsx) · [Metric definitions and source keys](metric-dictionary.md) · [Fictional exports](data/) · [Calculated results and exceptions](results.json)

## Three records to follow

- **Recover an event.** T001 moved out March 1. The first website post was March 4, the repost was March 7, and the lease started March 21. That gives 3 calendar days to first post and 17 from posting to lease start. Substituting the repost would report 6 days to listing. [Turnovers](data/turnovers.csv) · [Listing cycles](data/listings.csv) · [Posting history](data/posting_events.csv)
- **Choose a proxy.** APP001 was approved April 3 and its lease was signed April 7, a gap of 4 days. My original approval-to-signing calculation excluded gaps over 300 days. The four fictional gaps are 2, 4, 2 and 2 days. All four qualify, and the median is 2 days. If a future delivery record showed that the lease was sent April 4, approval to send would be 1 day. [Applications](data/applications.csv) · [Lease history](data/leases.csv)
- **Match visits to leases.** Two unique completed visits for APP002 relate to one signed lease. An identical repeat of a showing ID counts once. An unmatched visit is recorded as an exception. [Showings](data/showings.csv) · [Lease history](data/leases.csv)

## Reproduce the baseline

From the repository folder, run the following with Python 3.10 or newer. The benchmark calculation and independent verifier use the standard library. The Excel file opens on its own.

```sh
python build.py
python verify.py
```

The workbook includes the comparison, supporting calculations, source sheets and exceptions. Source rows, eligibility counts and alternative outcomes are also available in [results.json](results.json). The [independent check](verify.py) reads the original fictional CSVs separately from [the model](build.py).

## What I delivered and what to capture next

For the original assignment I investigated the records, decided what the available events could support, delivered the comparison and explained the limits. AI assisted with the code and materials for this fictional reconstruction. Its figures describe only these sample records.

For another reporting cycle, I would capture the first website posting and repost history, define the rent-ready sign-off, and retain the applicant selection, lease sent, fully executed, lease start and revenue start timestamps. The [field proposal](metric-dictionary.md#proposed-fields-for-the-next-reporting-cycle) identifies where each could be recorded and the question it answers.
