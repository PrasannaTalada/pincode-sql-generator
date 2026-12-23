
import csv

from openpyxl import Workbook

from app.services.file_service import extract_pincodes


def test_extract_unique_valid_pincodes(tmp_path):
    file_path = tmp_path / "pincodes.csv"
    with file_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerows(
            [
                ["Pincode", "Area"],
                ["500001", "A"],
                ["500002", "B"],
                ["500003", "C"],
                ["500001", "A"],
            ]
        )

    result = extract_pincodes(str(file_path))

    assert result["total_pincodes"] == 4
    assert result["unique_pincodes"] == 3

    assert result["pincodes"] == [
        "500001",
        "500002",
        "500003"
    ]


def test_invalid_pincodes_are_detected(tmp_path):
    file_path = tmp_path / "invalid_pincodes.csv"
    file_path.write_text(
        "Pincode\n500001\n12345\nABCDE\n500002\n", encoding="utf-8"
    )

    result = extract_pincodes(str(file_path))

    assert result["unique_pincodes"] == 2
    assert len(result["invalid_pincodes"]) == 2


def test_excel_uses_only_pincode_first_column(tmp_path):
    file_path = tmp_path / "pincodes.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Pincode", "State", "District", "Pick Up", "Delivery"])
    worksheet.append(["110001", "DELHI", "DELHI", "Normal Pick Up", "All Goods"])
    worksheet.append([110002, "DELHI", "DELHI", "Normal Pick Up", "All Goods"])
    workbook.save(file_path)

    result = extract_pincodes(file_path)

    assert result["pincodes"] == ["110001", "110002"]


def test_excel_row_range_uses_visible_sheet_row_numbers(tmp_path):
    file_path = tmp_path / "pincodes.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Pincode", "State"])
    worksheet.append(["110001", "DELHI"])
    worksheet.append(["110002", "DELHI"])
    worksheet.append(["110003", "DELHI"])
    worksheet.append(["110004", "DELHI"])
    workbook.save(file_path)

    result = extract_pincodes(file_path, start_row=3, end_row=4)

    assert result["pincodes"] == ["110002", "110003"]
