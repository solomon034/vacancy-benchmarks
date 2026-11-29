# Metric dictionary

All source rows, dates and results below are fictional. The private assignment is described only at the level needed to explain the methods. The demonstration defines its own units, cycle IDs and windows.

## 1. Days without revenue, all turns

How long had each turn lasted?

**Original assignment and calculation.** I combined move-outs and lease history for open and leased turns. The worksheet used move-in when present, then lease start, or the cutoff for an open turn. A recorded future endpoint could extend the historical interval past the reporting date.

**Fictional rule.** For move-outs in the six-month period, prefer recorded move-in to lease start. Stop at June 30 if the preferred date is later or missing. This is elapsed time against a date proxy. A planned date does not establish payment or future occupancy.

**Result.** 31 days (Lower quartile 23 days · 9 of 9 turns).

**Evidence that would improve the measure.** A dated revenue event and a choice between elapsed and forecast days.

## 2. Days without revenue, leased turns

How long until the next lease started?

**Original assignment and calculation.** The worksheet paired a move-out with the next lease start on the same unit. The saved pairs agree with the available unit histories. The original handling of ambiguous matches is undocumented.

**Fictional rule.** Find the next eligible same-unit lease start on or after move-out. Only starts reached by the cutoff contribute a duration. Show future starts separately. A start and a move-in can occur on different dates.

**Result.** 29 days (Lower quartile 28 days · 5 of 9 turns).

**Evidence that would improve the measure.** A reliable unit identifier and the next lease’s effective date.

## 3. Speed to listing

How quickly was a home posted?

**Original assignment and calculation.** The listing export did not contain all the website-post dates I needed. I recovered dates from audit history and recorded them in a manual lookup. The saved table cannot distinguish every original post from a repost on its own.

**Fictional rule.** Measure move-out to the first documented website post in the reporting period for the turn. A repost, a fallback date or no dated publication cannot establish the original post. Leave that duration out and report coverage.

**Result.** 4 days (Lower quartile 2.5 days · 7 of 9 turns).

**Evidence that would improve the measure.** A publication history with dated first-post and repost events.

## 4. Days on market

How long from website post to lease start?

**Original assignment and calculation.** The manual sheet used lease start minus the date posted to the website. Removal, signature and repost are different endpoints.

**Fictional rule.** Use the same first-post evidence as row 3, then require a qualifying lease start by the cutoff. A turn can qualify for speed to listing while still lacking a completed market interval.

**Result.** 25 days (Lower quartile 24 days · 5 of 9 turns).

**Evidence that would improve the measure.** A first-publication date and a lease start tied to the same listing cycle.

## 5. Rent-ready to revenue

Which date starts the readiness clock?

**Original assignment and calculation.** My delivered definition used Available On to Lease Start. The worksheet actually subtracted Rent Ready to Yes from Lease Start. The difference is the start field.

**Fictional rule.** On identical pairs, calculate Available On to lease start and Ready Yes to lease start. Show both medians and lower quartiles. Neither field establishes when money was received. Leave the comparison blank.

**Result.** 16 days · available to lease start (Lower quartile 14.75 days · 4 of 9 turns paired) / 18.5 days · ready flag to lease start (Lower quartile 16.75 days · 4 of 9 turns paired).

**Evidence that would improve the measure.** Agreement on whether the comparison starts at scheduled availability or confirmed readiness.

## 6. Speed to first applicant selection

When was the first approval recorded?

**Original assignment and calculation.** The original sheet grouped by property, unit and lease start. It kept the earliest receipt and approval and the latest signature. Its duration used approval minus listing start. The formulas were shifted by four source rows, so the original summary does not establish every individual match.

**Fictional rule.** Use a fictional turn/listing-cycle ID to find the first dated approval on that listing. This key is a demo decision. The first approved applicant can be different from the signer.

**Result.** 20 days (Lower quartile 17 days · 6 of 9 turns).

**Evidence that would improve the measure.** A persistent listing-cycle ID and an application-level approval history.

## 7. Speed to lease sent

Can we measure approval to sending?

**Original assignment and calculation.** I used approval to signing as the available proxy. The original method excluded gaps over 300 days. The saved tab already contained a filtered population; its subtraction formula does not show the filter.

**Fictional rule.** Use the signing applicant’s approval and the recorded signing date. Keep gaps from 0 through 300 days, inclusive. Show excluded gaps separately. A comparison to actual send time stays blank.

**Result.** 4 days · approval to signing (Lower quartile 3 days · 7 of 8 leases).

**Evidence that would improve the measure.** A timestamp for the first lease sent to the applicant.

## 8. Speed to lease executed

What does a signature prove?

**Original assignment and calculation.** My delivered definition used signing to lease start. One worksheet calculated signing to move-in. Another calculated approval to signing. The three intervals answer different questions.

**Fictional rule.** Label the displayed interval signed to lease start. Require both dates and a start reached by the cutoff. Without final execution time, leave the comparison blank.

**Result.** 6 days · signed to lease start (Lower quartile 5.5 days · 7 of 8 leases).

**Evidence that would improve the measure.** A final execution timestamp separate from applicant signature, effective start and move-in.

## 9. Occupancy

How much eligible inventory was occupied?

**Original assignment and calculation.** I used a dashboard figure. The supporting records do not reconstruct its dated inventory or eligibility rules.

**Fictional rule.** On June 30, divide occupied units by occupied plus vacant units in the fictional snapshot. Offline units are outside the denominator. This population is a demo decision.

**Result.** 72.7% occupied (8 occupied / 11 eligible units · June 30).

**Evidence that would improve the measure.** A dated unit roster and the dashboard’s definition of eligible inventory.

## 10. Showings to lease signed

How many completed visits per signed lease?

**Original assignment and calculation.** I described completed showings divided by unique signed leases matched through application IDs. The saved sheet instead used completed-showing rows from Last 6 Months and lease-key rows from Last 3 Months. The latter included repeated keys and rows without signing dates. The historical figure cannot verify a common-window ratio.

**Fictional rule.** Use unique new leases signed April through June. Count completed visits in the same period matched to the signing application and turn, on or before signing. A lease with no matching visit stays in the denominator. Report unmatched visits separately. Track, with no numerical target.

**Result.** 1.00 visits per signed lease (6 matched visits / 6 distinct signed leases).

**Evidence that would improve the measure.** Comparable dates, a unique lease ID, the signer’s application ID and unmatched-record reporting.

## 11. Ancillary charges per lease

What was charged and recorded as paid per lease?

**Original assignment and calculation.** The original workbook separately summarized charges and amounts recorded as paid, each with and without billbacks. It selected charge dates and divided by qualifying signed-date rows from a separate application extract. It did not join charges to unique executed leases.

**Fictional rule.** For the April–June signed-lease cohort, select charge rows on those leases by charge date inside the quarter. Show four totals and divide each by all distinct signed leases in the cohort. Billbacks are separately classified amounts billed back. Paid stored on a charge row has no payment date. Track, with no numerical target.

**Result.** $56.00 charged, with billbacks ($336.00 from 7 charges / 6 signed leases) / $40.00 charged, without ($240.00 from 4 charges / 6 signed leases) / $41.67 recorded paid, with billbacks ($250.00 from 7 charges / 6 signed leases) / $33.33 recorded paid, without ($200.00 from 4 charges / 6 signed leases).

**Evidence that would improve the measure.** A persistent lease key, documented charge categories and dated payment allocations for a cash-receipts measure.

## Shared conventions

Calendar-day subtraction, with zero for the same day. The lower quartile uses linear interpolation at the 25% position (inclusive method). Missing dates stay missing. A duration with no eligible records has no median. A ratio with a zero denominator is undefined. Numerical benchmark targets are not supplied for this fictional business. Rows 5, 7 and 8 deliberately have no comparison. Rows 10 and 11 are tracking measures.
