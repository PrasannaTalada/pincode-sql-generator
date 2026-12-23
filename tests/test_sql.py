
import config

from app.services.sql_service import generate_sql


def test_generate_sql_file(tmp_path):
    records = [
        {
            "pincode": "500001",
            "name": "Hyderabad",
            "state": "Telangana",
            "district": "Hyderabad"
        },
        {
            "pincode": "500002",
            "name": "Moghalpura",
            "state": "Telangana",
            "district": "Hyderabad"
        }
    ]

    result = generate_sql(records, str(tmp_path))

    assert result["total_records"] == 2
    assert result["total_batches"] == 1

    sql_file = tmp_path / result["filename"]

    assert sql_file.exists()

    sql_content = sql_file.read_text(encoding="utf-8")

    assert "INSERT INTO public.states" in sql_content
    assert "INSERT INTO public.cities" in sql_content
    assert "INSERT INTO public.pincodes" in sql_content
    assert "Hyderabad" in sql_content
    assert "Moghalpura" in sql_content
    assert "WHERE NOT EXISTS" in sql_content
    assert "ON CONFLICT (pincode)" not in sql_content
    assert "CREATE TABLE" not in sql_content


def test_sql_escapes_single_quotes(tmp_path):
    records = [
        {
            "pincode": "500001",
            "name": "King's Colony",
            "state": "Telangana",
            "district": "Hyderabad"
        }
    ]

    result = generate_sql(records, str(tmp_path))

    sql_file = tmp_path / result["filename"]
    sql_content = sql_file.read_text(encoding="utf-8")

    assert "'King''s Colony'" in sql_content


def test_multiple_areas_are_inserted_as_individual_records(tmp_path):
    records = [
        {
            "pincode": "500001",
            "name": "Hyderabad GPO",
            "state": "Telangana",
            "district": "Hyderabad",
        },
        {
            "pincode": "500001",
            "name": "Moazzampura",
            "state": "Telangana",
            "district": "Hyderabad",
        },
    ]

    result = generate_sql(records, tmp_path)
    content = (tmp_path / result["filename"]).read_text(encoding="utf-8")

    assert result["total_records"] == 2
    assert "'500001', 'Hyderabad GPO'" in content
    assert "'500001', 'Moazzampura'" in content


def test_duplicate_area_records_are_removed(tmp_path):
    record = {
        "pincode": "500001",
        "name": "Hyderabad GPO",
        "state": "Telangana",
        "district": "Hyderabad",
    }

    result = generate_sql([record, dict(record)], tmp_path)

    assert result["total_records"] == 1
    assert result["duplicate_records_removed"] == 1


def test_batches_are_configurable(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SQL_BATCH_SIZE", 1)
    records = [
        {"pincode": "500001", "name": "A", "state": "Telangana", "district": "X"},
        {"pincode": "500002", "name": "B", "state": "Telangana", "district": "X"},
    ]

    result = generate_sql(records, tmp_path)

    assert result["total_batches"] == 2
