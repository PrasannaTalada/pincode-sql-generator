from datetime import datetime
import json
from pathlib import Path

import config


# Match names already used by bringex-logistics-be/src/sqlscripts/insert_states.sql.
STATE_ALIASES = {
    "andaman and nicobar islands": "Andaman & Nicobar",
    "dadra and nagar haveli": "Dadra & Nagar Haveli",
    "daman and diu": "Daman & Diu",
    "jammu and kashmir": "Jammu & Kashmir",
    "odissa": "Odisha",
    "orissa": "Odisha",
    "pondicherry": "Pondicherry",
    "puducherry": "Pondicherry",
}


def escape_sql(value):
    if value is None:
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def normalise_state(value):
    value = " ".join(str(value or "").split())
    return STATE_ALIASES.get(value.casefold(), value)


def normalise_post_offices(records):
    """Create one row per distinct pincode/area/state/city combination."""
    normalised = []
    seen = set()
    truncated_count = 0
    duplicate_count = 0

    for record in records:
        pincode = str(record.get("pincode") or "").strip()
        area = " ".join(str(record.get("name") or "").split())
        state = normalise_state(record.get("state"))
        city = " ".join(str(record.get("district") or "").split())
        if not all((pincode, area, state, city)):
            continue

        if len(area) > config.AREA_MAX_LENGTH:
            area = area[: config.AREA_MAX_LENGTH]
            truncated_count += 1

        key = (
            pincode,
            area.casefold(),
            state.casefold(),
            city.casefold(),
        )
        if key in seen:
            duplicate_count += 1
            continue
        seen.add(key)

        normalised.append(
            {
                "pincode": pincode,
                "area": area,
                "state": state,
                "city": city,
            }
        )

    return normalised, {
        "truncated_areas": truncated_count,
        "duplicate_records_removed": duplicate_count,
    }


def _write_dimension_sql(sql_file, records):
    states = sorted({record["state"] for record in records}, key=str.casefold)
    cities = sorted(
        {(record["state"], record["city"]) for record in records},
        key=lambda item: (item[0].casefold(), item[1].casefold()),
    )

    sql_file.write(
        "-- Ensure the parent country exists.\n"
        "INSERT INTO public.countries (name, created_at, updated_at)\n"
        "VALUES ('India', NOW(), NOW())\n"
        "ON CONFLICT (name) DO NOTHING;\n\n"
    )

    if states:
        values = ",\n".join(f"    ({escape_sql(state)})" for state in states)
        sql_file.write(
            "-- Create API states that are not already present. zone_id remains NULL.\n"
            "INSERT INTO public.states (name, country_id, zone_id, created_at, updated_at)\n"
            "SELECT v.name, c.id, NULL, NOW(), NOW()\n"
            f"FROM (VALUES\n{values}\n) AS v(name)\n"
            "JOIN public.countries c ON c.name = 'India'\n"
            "ON CONFLICT (name, country_id) DO NOTHING;\n\n"
        )

    if cities:
        values = ",\n".join(
            f"    ({escape_sql(state)}, {escape_sql(city)})" for state, city in cities
        )
        sql_file.write(
            "-- District is used as the Bringex city name.\n"
            "INSERT INTO public.cities (name, state_id, created_at, updated_at)\n"
            "SELECT v.city_name, s.id, NOW(), NOW()\n"
            f"FROM (VALUES\n{values}\n) AS v(state_name, city_name)\n"
            "JOIN public.countries c ON c.name = 'India'\n"
            "JOIN public.states s ON s.name = v.state_name AND s.country_id = c.id\n"
            "ON CONFLICT (name, state_id) DO NOTHING;\n\n"
        )


def _write_file_header(sql_file):
    sql_file.write(
        "-- Generated for the existing Bringex PostgreSQL schema.\n"
        "-- Idempotent: existing countries, states, cities and pincodes are preserved.\n"
        "-- Each distinct API post office is inserted as an individual pincode/area row.\n"
        "-- Duplicate pincode/area/state/city combinations are skipped.\n\n"
    )


def _write_pincode_batch(sql_file, batch, batch_number, total_batches):
    values = ",\n".join(
        "    ("
        f"{escape_sql(record['pincode'])}, "
        f"{escape_sql(record['area'])}, "
        f"{escape_sql(record['state'])}, "
        f"{escape_sql(record['city'])}"
        ")"
        for record in batch
    )
    sql_file.write(
        f"-- Pincode batch {batch_number} of {total_batches}\n"
        "BEGIN;\n"
        "INSERT INTO public.pincodes\n"
        "    (pincode, area, state_id, city_id, longitude, latitude, created_at, updated_at)\n"
        "SELECT v.pincode, v.area, s.id, ci.id, 0, 0, NOW(), NOW()\n"
        f"FROM (VALUES\n{values}\n"
        ") AS v(pincode, area, state_name, city_name)\n"
        "JOIN public.countries c ON c.name = 'India'\n"
        "JOIN public.states s ON s.name = v.state_name AND s.country_id = c.id\n"
        "JOIN public.cities ci ON ci.name = v.city_name AND ci.state_id = s.id\n"
        "WHERE NOT EXISTS (\n"
        "    SELECT 1\n"
        "    FROM public.pincodes existing\n"
        "    WHERE existing.pincode = v.pincode\n"
        "      AND LOWER(BTRIM(COALESCE(existing.area, ''))) = LOWER(BTRIM(v.area))\n"
        "      AND existing.state_id = s.id\n"
        "      AND existing.city_id = ci.id\n"
        ");\n"
        "COMMIT;\n\n"
    )


def generate_sql(
    records,
    output_folder,
    filename=None,
    *,
    records_are_collapsed=False,
    warning_metrics=None,
):
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)
    filename = filename or f"bringex_pincodes_{datetime.now():%Y%m%d_%H%M%S}.sql"
    file_path = output_folder / filename

    if records_are_collapsed:
        records = list(records)
        warnings = warning_metrics or {
            "truncated_areas": 0,
            "duplicate_records_removed": 0,
        }
    else:
        records, warnings = normalise_post_offices(records)
    total_records = len(records)
    total_batches = (total_records + config.SQL_BATCH_SIZE - 1) // config.SQL_BATCH_SIZE

    with file_path.open("w", encoding="utf-8", newline="\n") as sql_file:
        _write_file_header(sql_file)
        _write_dimension_sql(sql_file, records)

        for batch_number, start in enumerate(
            range(0, total_records, config.SQL_BATCH_SIZE), start=1
        ):
            batch = records[start : start + config.SQL_BATCH_SIZE]
            _write_pincode_batch(sql_file, batch, batch_number, total_batches)

    return {
        "file_path": str(file_path),
        "filename": filename,
        "total_records": total_records,
        "total_batches": total_batches,
        **warnings,
    }


def generate_sql_from_jsonl(records_path, output_folder, filename, warning_metrics):
    """Generate SQL with bounded memory from newline-delimited collapsed records."""
    records_path = Path(records_path)
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)
    file_path = output_folder / filename

    total_records = 0
    dimension_records = {}
    with records_path.open("r", encoding="utf-8") as records_file:
        for line in records_file:
            if not line.strip():
                continue
            record = json.loads(line)
            total_records += 1
            dimension_records[(record["state"], record["city"])] = record

    total_batches = (total_records + config.SQL_BATCH_SIZE - 1) // config.SQL_BATCH_SIZE
    with file_path.open("w", encoding="utf-8", newline="\n") as sql_file:
        _write_file_header(sql_file)
        _write_dimension_sql(sql_file, dimension_records.values())

        batch = []
        batch_number = 0
        with records_path.open("r", encoding="utf-8") as records_file:
            for line in records_file:
                if not line.strip():
                    continue
                batch.append(json.loads(line))
                if len(batch) == config.SQL_BATCH_SIZE:
                    batch_number += 1
                    _write_pincode_batch(sql_file, batch, batch_number, total_batches)
                    batch = []
        if batch:
            batch_number += 1
            _write_pincode_batch(sql_file, batch, batch_number, total_batches)

    return {
        "file_path": str(file_path),
        "filename": filename,
        "total_records": total_records,
        "total_batches": total_batches,
        **warning_metrics,
    }
