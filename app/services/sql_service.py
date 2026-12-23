
import os
from datetime import datetime

BATCH_SIZE = 5000


def escape_sql(value):
    """Safely escape text values for PostgreSQL SQL literals."""
    if value is None:
        return "NULL"

    value = str(value).strip()
    value = value.replace("'", "''")

    return f"'{value}'"


def generate_sql(records, output_folder):
    os.makedirs(output_folder, exist_ok=True)

    filename = f"post_offices_{datetime.now():%Y%m%d_%H%M%S}.sql"
    file_path = os.path.join(output_folder, filename)

    # Clean and validate records
    cleaned_records = []

    for record in records:
        pincode = str(record.get("pincode") or "").strip()
        name = str(record.get("name") or "").strip()
        state = str(record.get("state") or "").strip()
        district = str(record.get("district") or "").strip()

        if not all([pincode, name, state, district]):
            continue

        cleaned_records.append((pincode, name, state, district))

    total_records = len(cleaned_records)
    total_batches = (total_records + BATCH_SIZE - 1) // BATCH_SIZE

    with open(file_path, "w", encoding="utf-8") as sql_file:

        sql_file.write("""
CREATE TABLE IF NOT EXISTS public.post_offices (
    id BIGSERIAL PRIMARY KEY,
    pincode VARCHAR(6) NOT NULL,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT NOT NULL,
    CONSTRAINT uq_post_office
        UNIQUE (pincode, name, state, district)
);

""")

        for batch_number, start in enumerate(
            range(0, total_records, BATCH_SIZE), start=1
        ):
            batch = cleaned_records[start:start + BATCH_SIZE]

            sql_file.write(f"\n-- Batch {batch_number} of {total_batches}\n")
            sql_file.write("BEGIN;\n")

            sql_file.write("""
INSERT INTO public.post_offices
(pincode, name, state, district)
VALUES
""")

            values = []

            for pincode, name, state, district in batch:
                row = (
                    f"({escape_sql(pincode)}, "
                    f"{escape_sql(name)}, "
                    f"{escape_sql(state)}, "
                    f"{escape_sql(district)})"
                )
                values.append(row)

            sql_file.write(",\n".join(values))
            sql_file.write("""
ON CONFLICT (pincode, name, state, district)
DO NOTHING;

COMMIT;
""")

    return {
        "file_path": file_path,
        "filename": filename,
        "total_records": total_records,
        "total_batches": total_batches
    }
