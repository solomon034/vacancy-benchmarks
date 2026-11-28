# How long do vacancies last?

This example uses fictional records to demonstrate a measurement problem I encountered while preparing benchmarks at work. On September 30, 2025, the median completed vacancy lasted 10 days across six periods. The median days observed across all nine vacancies that had started was 12 days. V08 contributed 29 observed days while open. When it closed on October 7, it contributed 36 days to both calculations.

Use the Excel workbook to inspect the dates and formulas, then compare the results with the source CSV and the independent verification script. I investigated source records and documented the measures in the original assignment. AI helped prepare the fictional data, workbook and checks for this example.

[Open the interactive case study](https://samuelsvanegas.blogspot.com/2026/11/vacancy-benchmarks.html)

## See the vacancies behind the medians

In this fictional sample, the six vacancies completed by September 30, 2025 had a median of **10 days**. Across all nine that had started, the median time observed was **12 days**.

![Comparison of September 30 vacancy durations. Six completed periods have a median of 10 days. Adding three still-open periods aged 5, 29 and 81 days puts the observed median at 12 days.](vacancy-comparison.png)

| Question on September 30 | Periods counted | Days, shortest to longest | Median |
| --- | ---: | --- | ---: |
| How long did completed vacancies last? | 6 | 0, 2, **8**, **12**, 20, 24 | **10 days** |
| How much time had we observed per vacancy that had started? | 9 | 0, 2, 5, 8, **12**, 20, 24, 29, 81 | **12 days** |

[Excel workbook](vacancy-benchmarks.xlsx) · [Source CSV](vacancies.csv) · [Interactive vacancy timeline](vacancy-explorer.html)

To try the timeline, download the HTML file and open it in a browser. Switch from September 30 to October 7 to see which vacancies enter the sample and how the medians change. It works offline.

### Follow one period

V08 started September 1 and closed October 7. A later export contains both dates, but on September 30 its closing date was still in the future. It contributes **29 days** to the observed measure and has **no value** in the completed measure. Counting its full 36 days would use information from after the cutoff.

### What the two numbers tell us

The first describes the periods whose full length was known by the cutoff. The second includes the time already spent on open vacancies, including V07, which had reached 81 days. It mixes final durations with elapsed ages. It cannot tell us how long the open vacancies eventually last. Open periods can be young or old, so adding them can move the median in either direction or leave it unchanged.

### Rules you can inspect in Excel

One row represents one vacancy period. Dates are calendar dates. Subtract start from end, so a same-day start and close contributes a genuine zero. A missing closing date means the period is open in this exercise. A recorded close after the cutoff also counts as open as of that date. A start after the cutoff excludes the row from both counts. Equal-to-cutoff dates are included. The sample has ten rows, of which one had yet to start.

Open the **Benchmark** sheet for the two results and the **Periods** sheet for the dates and visible row formulas. Select any calculated cell to inspect its formula. The reference date is in `Benchmark!C4`. The published result uses a fixed date. To try a different snapshot, edit it in a copy.

### Reproduce the check

[verify.py](verify.py) checks the workbook against an independent calculation from the CSV. The result and the worked example are readable without running Python.

Download the repository, keep the files together and open a terminal in that folder. From that folder, run the following with Python 3.9 or newer:

```sh
python -m pip install openpyxl
python verify.py
```

The script reads the published workbook’s saved formula results and compares them against Python date arithmetic and medians calculated directly from the CSV. Use the original September 30 version for this check. The workbook itself does not require Python.

For a live formula check, run `python verify.py --recalculate` with LibreOffice's `soffice` executable on your PATH. It works on temporary copies. On August 1, 2025, there were no completed periods and one open period aged 21 days. On October 7, V08 had closed, seven periods were complete and all ten had started. Both medians on that date were 12 days.

### Project background

This example uses fictional records to demonstrate a measurement problem I encountered while preparing benchmarks at work. In the professional assignment, I investigated which records could answer the questions, looked up missing dates and documented what the measures meant. AI prepared this separate workbook, dataset and verification materials for the portfolio demonstration. The sample illustrates the method. It provides no estimate of performance for an actual business.
