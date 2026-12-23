from fastapi.testclient import TestClient

from app import app


def test_csv_upload_returns_sql_file(monkeypatch, tmp_path):
    import app.routes.upload_routes as upload_routes
    import app.services.job_service as job_service

    monkeypatch.setattr(upload_routes.config, "UPLOAD_FOLDER", tmp_path / "uploads")
    monkeypatch.setattr(job_service.config, "JOB_FOLDER", tmp_path / "jobs")
    upload_routes.config.UPLOAD_FOLDER.mkdir()

    received_limit = []

    async def fake_process(
        job_id, upload_path, limit=None, start_row=2, end_row=None
    ):
        received_limit.append((limit, start_row, end_row))
        sql_filename = f"bringex_pincodes_{job_id}.sql"
        job_directory = job_service.config.JOB_FOLDER / job_id
        (job_directory / sql_filename).write_text(
            "INSERT INTO public.pincodes SELECT 1;", encoding="utf-8"
        )
        job_service.write_job_status(
            job_id,
            status="completed",
            phase="completed",
            sql_filename=sql_filename,
            processed_pincodes=1,
            total_batches=1,
        )

    monkeypatch.setattr(upload_routes, "process_job", fake_process)

    with TestClient(app) as client:
        response = client.post(
            "/upload",
            files={"file": ("pincodes.csv", b"Pincode\n500001\n", "text/csv")},
            data={"limit": "1", "start_row": "2", "end_row": "10"},
        )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/sql")
    assert "attachment;" in response.headers["content-disposition"]
    assert "INSERT INTO public.pincodes" in response.text
    assert received_limit == [(1, 2, 10)]


def test_text_response_mode_has_sql_body_without_attachment(monkeypatch, tmp_path):
    import app.routes.upload_routes as upload_routes
    import app.services.job_service as job_service

    monkeypatch.setattr(upload_routes.config, "UPLOAD_FOLDER", tmp_path / "uploads")
    monkeypatch.setattr(job_service.config, "JOB_FOLDER", tmp_path / "jobs")
    upload_routes.config.UPLOAD_FOLDER.mkdir()

    async def fake_process(
        job_id, upload_path, limit=None, start_row=2, end_row=None
    ):
        sql_filename = f"bringex_pincodes_{job_id}.sql"
        job_directory = job_service.config.JOB_FOLDER / job_id
        (job_directory / sql_filename).write_text(
            "INSERT INTO public.pincodes SELECT 1;", encoding="utf-8"
        )
        job_service.write_job_status(
            job_id,
            status="completed",
            sql_filename=sql_filename,
            processed_pincodes=1,
            total_batches=1,
        )

    monkeypatch.setattr(upload_routes, "process_job", fake_process)

    with TestClient(app) as client:
        response = client.post(
            "/upload",
            files={"file": ("pincodes.csv", b"Pincode\n500001\n", "text/csv")},
            data={"response_mode": "text"},
        )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/sql")
    assert "content-disposition" not in response.headers
    assert response.text == "INSERT INTO public.pincodes SELECT 1;"
