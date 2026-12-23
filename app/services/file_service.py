
import csv
import re
from pathlib import Path

import openpyxl
import xlrd


PINCODE_PATTERN = re.compile(r"[1-9][0-9]{5}")


def _csv_values(file_path):
    with open(file_path, "r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.reader(csv_file)
        next(reader, None)
        for row in reader:
            yield row[0] if row else None


def _xlsx_values(file_path):
    workbook = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    try:
        worksheet = workbook.active
        rows = worksheet.iter_rows(min_col=1, max_col=1, values_only=True)
        next(rows, None)
        for row in rows:
            yield row[0] if row else None
    finally:
        workbook.close()


def _xls_values(file_path):
    workbook = xlrd.open_workbook(file_path, on_demand=True)
    try:
        worksheet = workbook.sheet_by_index(0)
        for row_index in range(1, worksheet.nrows):
            yield worksheet.cell_value(row_index, 0)
    finally:
        workbook.release_resources()


def _normalise_cell(value):
    if value is None:
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    value = str(value).strip()
    if value.endswith(".0") and value[:-2].isdigit():
        return value[:-2]
    return value


def extract_pincodes(file_path, start_row=2, end_row=None):
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError("Uploaded file not found")

    extension = file_path.suffix.lower()
    readers = {
        ".csv": _csv_values,
        ".xlsx": _xlsx_values,
        ".xls": _xls_values,
    }
    reader = readers.get(extension)
    if reader is None:
        raise ValueError("Unsupported file format")

    pincodes = []
    invalid_pincodes = []

    for row_number, value in enumerate(reader(file_path), start=2):
        if row_number < start_row:
            continue
        if end_row is not None and row_number > end_row:
            break

        pincode = _normalise_cell(value)
        if not pincode:
            continue

        if PINCODE_PATTERN.fullmatch(pincode):
            pincodes.append(pincode)
        else:
            invalid_pincodes.append(pincode)

    unique_pincodes = list(dict.fromkeys(pincodes))

    return {
        "pincodes": unique_pincodes,
        "total_pincodes": len(pincodes),
        "unique_pincodes": len(unique_pincodes),
        "invalid_pincodes": invalid_pincodes,
        "start_row": start_row,
        "end_row": end_row,
    }
