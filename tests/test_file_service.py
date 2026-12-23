
import pandas as pd

from app.services.file_service import extract_pincodes


def test_extract_unique_valid_pincodes(tmp_path):
    file_path = tmp_path / "pincodes.csv"

    data = {
        "Pincode": ["500001", "500002", "500003", "500001"],
        "Area": ["A", "B", "C", "A"]
    }

    pd.DataFrame(data).to_csv(file_path, index=False)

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

    data = {
        "Pincode": ["500001", "12345", "ABCDE", "500002"]
    }

    pd.DataFrame(data).to_csv(file_path, index=False)

    result = extract_pincodes(str(file_path))

    assert result["unique_pincodes"] == 2
    assert len(result["invalid_pincodes"]) == 2
