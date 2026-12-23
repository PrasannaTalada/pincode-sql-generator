
import pandas as pd
import re
import os


def extract_pincodes(file_path):

    # Check whether file exists
    if not os.path.exists(file_path):
        raise FileNotFoundError("Uploaded file not found")

    # Read Excel or CSV
    extension = os.path.splitext(file_path)[1].lower()

    if extension in [".xlsx", ".xls"]:

        df = pd.read_excel(
        file_path,
        header=0,
        dtype=str
    )

    elif extension == ".csv":

        df = pd.read_csv(
        file_path,
        header=0,
        dtype=str
    )

    else:
        raise ValueError("Unsupported file format")

    # Check whether file has columns
    if df.empty or df.shape[1] == 0:
        raise ValueError("Uploaded file is empty")

    # Read first column only
    pincode_column = df.iloc[:, 0]

    pincodes = []
    invalid_pincodes = []

    for value in pincode_column:

        # Ignore empty values
        if pd.isna(value):
            continue

        pincode = str(value).strip()

        # Ignore empty strings
        if not pincode:
            continue

        # Validate six-digit Indian pincode
        if re.fullmatch(r"[1-9][0-9]{5}", pincode):

            pincodes.append(pincode)

        else:

            invalid_pincodes.append(pincode)

    # Remove duplicates while preserving order
    unique_pincodes = list(dict.fromkeys(pincodes))

    return {
        "pincodes": unique_pincodes,
        "total_pincodes": len(pincodes),
        "unique_pincodes": len(unique_pincodes),
        "invalid_pincodes": invalid_pincodes
    }
