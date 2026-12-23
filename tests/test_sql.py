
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

    assert "INSERT INTO public.post_offices" in sql_content
    assert "Hyderabad" in sql_content
    assert "Moghalpura" in sql_content
    assert "ON CONFLICT" in sql_content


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
