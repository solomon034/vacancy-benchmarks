"""Check the published Excel example against its fictional CSV. Requires openpyxl."""

import argparse
import csv
import shutil
import subprocess
from tempfile import TemporaryDirectory
from datetime import date, datetime
from pathlib import Path
from statistics import median

from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator
from openpyxl.utils.cell import coordinate_from_string


ROOT = Path(__file__).resolve().parent
AS_OF = date(2025, 9, 30)
FIRST_ROW = 6


def check(actual, expected, location):
    if actual != expected:
        raise ValueError(f"{location}: expected {expected!r}, found {actual!r}")


def cell_value(cell):
    value = cell.value
    if isinstance(value, datetime):
        return value.date()
    return None if value == "" else value


def calculate(start, end, cutoff):
    """Return status, completed days, and observed days at the requested cutoff."""
    if end is not None and end < start:
        raise ValueError(f"End date {end} precedes start date {start}")
    if start > cutoff:
        return "Future", None, None
    if end is None or end > cutoff:
        return "Open", None, (cutoff - start).days
    duration = (end - start).days
    return "Completed", duration, duration


def check_row_formulas(sheet, row):
    # Translating the first data row independently catches shifted/copied references.
    for column in "DEF":
        first = sheet[f"{column}{FIRST_ROW}"]
        target = sheet[f"{column}{row}"]
        check(first.data_type, "f", first.coordinate)
        expected = Translator(first.value, origin=first.coordinate).translate_formula(
            target.coordinate
        )
        location = f"{sheet.title}!{target.coordinate} formula"
        check(target.value, expected, location)
        for token in Tokenizer(target.value).items:
            if token.subtype == "RANGE" and "!" not in token.value:
                _, referenced_row = coordinate_from_string(token.value.replace("$", ""))
                check(referenced_row, row, f"{location} reference {token.value}")


def verify(filename, records, cutoff):
    saved = load_workbook(filename, data_only=True)
    formulas = load_workbook(filename, data_only=False)
    periods = saved["Periods"]
    summary = saved["Benchmark"]
    check(cell_value(summary["C4"]), cutoff, "Benchmark!C4")
    seen = set()
    completed, observed = [], []
    for row, record in enumerate(records, start=FIRST_ROW):
        key = record["period_id"]
        if not key or key in seen:
            raise ValueError(f"Missing or repeated period ID in CSV at data row {row - 5}")
        seen.add(key)
        start = date.fromisoformat(record["start_date"])
        end = date.fromisoformat(record["end_date"]) if record["end_date"] else None
        status, duration, elapsed = calculate(start, end, cutoff)
        expected = (key, start, end, status, duration, elapsed)
        for column, value in zip("ABCDEF", expected):
            cell = periods[f"{column}{row}"]
            check(cell_value(cell), value, f"Periods!{cell.coordinate} ({key})")
        check_row_formulas(formulas["Periods"], row)
        if duration is not None:
            completed.append(duration)
        if elapsed is not None:
            observed.append(elapsed)

    # The source and workbook must have the same population, including exclusions.
    sheet_ids = [
        cell.value
        for (cell,) in periods.iter_rows(min_row=FIRST_ROW, min_col=1, max_col=1)
        if cell.value in seen or (isinstance(cell.value, str)
                                  and cell.value.startswith("V") and cell.value[1:].isdigit())
    ]
    check(sheet_ids, [record["period_id"] for record in records], "Periods row IDs")
    last_row = FIRST_ROW + len(records) - 1
    for cell, value in (
        ("B8", median(completed) if completed else None),
        ("E8", median(observed) if observed else None),
        ("B10", len(completed)), ("E10", len(observed)),
    ):
        formula = formulas["Benchmark"][cell]
        check(formula.data_type, "f", f"Benchmark!{cell} formula")
        source_column = "E" if cell.startswith("B") else "F"
        column_range = f"Periods!{source_column}{FIRST_ROW}:{source_column}{last_row}"
        refs = [t.value.replace("$", "").replace("'", "") for t in
                Tokenizer(formula.value).items if t.subtype == "RANGE" and "!" in t.value]
        check(refs, [column_range], f"Benchmark!{cell} source range")
        check(cell_value(summary[cell]), value, f"Benchmark!{cell} saved result")

    # Match the worked V08 example to its verified source row, including the dates.
    trace_row = FIRST_ROW + next(i for i, rec in enumerate(records) if rec["period_id"] == "V08")
    for card_cell, source_column in (("B14", "B"), ("C14", "C"), ("E14", "D"), ("F14", "F")):
        check(cell_value(summary[card_cell]), cell_value(periods[f"{source_column}{trace_row}"]),
              f"Benchmark!{card_cell} V08 trace")

    print(f"Matched {len(records)} CSV rows and their Excel results as of {cutoff}.")
    for label, values in (("Completed", completed), ("Observed", observed)):
        result = f"{median(values):g} days" if values else "no observations"
        print(f"  {label}: {sorted(values)}. Median: {result}.")


def recalculate(filename, records):
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        raise SystemExit("Recalculation needs LibreOffice (soffice or libreoffice on PATH).")
    for cutoff in (date(2025, 8, 1), AS_OF, date(2025, 10, 7)):
        with TemporaryDirectory() as temporary:
            scratch = Path(temporary)
            copy = scratch / filename.name
            results = scratch / "recalculated"
            results.mkdir()
            book = load_workbook(filename)
            book["Benchmark"]["C4"] = cutoff
            book.save(copy)
            book.close()
            subprocess.run(
                [office, f"-env:UserInstallation={(scratch / 'profile').as_uri()}", "--headless",
                 "--convert-to", "xlsx", "--outdir", str(results), str(copy)],
                check=True, timeout=90, capture_output=True,
            )
            verify(results / copy.name, records, cutoff)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalculate", action="store_true",
                        help="also recalculate three temporary workbook copies with LibreOffice")
    args = parser.parse_args()
    with (ROOT / "vacancies.csv").open(encoding="utf-8", newline="") as source:
        records = list(csv.DictReader(source))
    filename = ROOT / "vacancy-benchmarks.xlsx"
    verify(filename, records, AS_OF)
    if args.recalculate:
        recalculate(filename, records)


if __name__ == "__main__":
    main()
