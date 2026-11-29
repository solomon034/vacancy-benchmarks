# Verification of the fictional June 30 baseline

Run `python verify.py` from this folder. It reads the seven CSVs into SQLite, calculates the eleven results separately from the main builder, compares them with `results.json`, and checks the saved values and formulas in the workbook. It needs Python's standard library. To check a copy saved by a spreadsheet application, run `python verify.py --workbook "path/to/copy.xlsx"`.

The source check passed for all eleven measures. It also checked both readiness dates, the lower quartile and count behind each duration, the withheld comparisons and both Track entries.

| Check | What the source rows establish |
| --- | --- |
| Future and missing dates | T06 had accrued 29 days by June 30. Its recorded July start would imply 41 days from move-out. T05 has a repost and a fallback date, with no confirmed original publication. |
| Event evidence | E03 records T03’s April 7 publication. E04 records its April 9 repost. A04 has two completed visits, a dated application, a signature and a separately dated conversion. A06 has a tenant status and no signature or conversion date. |
| Different people | A01 was the first approved application on T01. A02 signed its lease. |
| Boundaries | A 300-day approval-to-signing interval qualifies. A 301-day interval does not. A temporary input change tests 299 days. A second temporary change checks that a same-unit lease starting on move-out day contributes zero elapsed days. Both changes exist only in memory. |
| Showing windows | The six signed leases stay fixed. The aligned window includes six visits and gives 1.0 per lease. Extending just the visit window adds S01, S02 and S07 and gives 1.5. Quarter visits S10 and S11 lack a qualifying match. Signed lease L04 has no matching quarter visit and stays in the denominator. |
| Accounting | Seven eligible charge rows total $336 charged and $250 recorded as paid. Excluding billbacks leaves four rows, $240 charged and $200 recorded as paid. All four figures use charge dates and the same six-lease denominator. |

The workbook checks compare the numeric cells, row counts, charge totals, denominators and saved formula results with the CSV calculations. They do not identify an undocumented historical dashboard denominator or supply missing send, execution, conversion or payment events.

## Spreadsheet engine tested

The bundled OpenAI spreadsheet engine (`@oai/artifact-tool`) recalculated the workbook. The final XLSX was reopened in that engine. On a separate copy, changes to a publication date, a charge amount and a lease-start date propagated to the relevant formulas, including a zero-day next lease start. Restoring the inputs and exporting the copy reproduced all eleven results in the independent check. The Baseline sheet has A4 landscape, one-page print settings. Native Microsoft Excel and LibreOffice were unavailable for this run.
