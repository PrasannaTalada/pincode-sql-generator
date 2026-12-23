from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

import config
from app.services.job_service import create_job, process_job, read_job_status


router = APIRouter()


@router.get("/", name="health_check")
async def health_check():
    return {
        "success": True,
        "message": "Bringex Pincode SQL Generator API is running",
        "docs": "/docs",
    }


@router.post(
    "/upload",
    name="upload_file",
    response_class=FileResponse,
    responses={
        200: {
            "description": "Generated PostgreSQL insert script",
            "content": {"application/sql": {}},
        }
    },
)
async def upload_file(
    file: UploadFile = File(...),
    limit: int | None = Form(default=None, ge=1),
    start_row: int = Form(default=2, ge=2),
    end_row: int | None = Form(default=None, ge=2),
    response_mode: Literal["file", "text"] = Form(default="file"),
):
    if end_row is not None and end_row < start_row:
        raise HTTPException(
            status_code=400,
            detail="end_row must be greater than or equal to start_row",
        )

    source_filename = Path(file.filename or "").name
    extension = Path(source_filename).suffix.lower().lstrip(".")
    if extension not in config.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only XLSX, XLS and CSV files are allowed",
        )

    job_id = str(uuid4())
    upload_path = config.UPLOAD_FOLDER / f"{job_id}.{extension}"
    size = 0
    try:
        with upload_path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > config.MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds the {config.MAX_FILE_SIZE_MB} MB limit",
                    )
                destination.write(chunk)
    except Exception:
        upload_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    if size == 0:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    create_job(job_id, source_filename)
    await process_job(
        job_id,
        upload_path,
        limit=limit,
        start_row=start_row,
        end_row=end_row,
    )
    job = read_job_status(job_id)
    if not job or job.get("status") != "completed" or not job.get("sql_filename"):
        error = job.get("error") if job else "Processing status was not created"
        raise HTTPException(status_code=502, detail=f"SQL generation failed: {error}")

    file_path = config.JOB_FOLDER / job_id / job["sql_filename"]
    if not file_path.is_file():
        raise HTTPException(status_code=500, detail="Generated SQL file was not found")
    return FileResponse(
        file_path,
        filename=job["sql_filename"] if response_mode == "file" else None,
        media_type="application/sql",
        headers={
            "X-Processed-Pincodes": str(job.get("processed_pincodes", 0)),
            "X-Available-Pincodes": str(job.get("available_unique_pincodes", 0)),
            "X-Selected-Pincodes": str(job.get("selected_unique_pincodes", 0)),
            "X-Start-Row": str(job.get("start_row", start_row)),
            "X-End-Row": str(job.get("end_row") or ""),
            "X-SQL-Batches": str(job.get("total_batches", 0)),
            "X-Failed-Pincodes": str(job.get("failed_pincodes_count", 0)),
            "X-Not-Found-Pincodes": str(job.get("not_found_pincodes_count", 0)),
            "X-Truncated-Areas": str(job.get("truncated_areas", 0)),
            "X-Duplicate-Records-Removed": str(
                job.get("duplicate_records_removed", 0)
            ),
        },
    )
