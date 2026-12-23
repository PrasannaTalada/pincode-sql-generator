import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

import config
from app.services.file_service import extract_pincodes
from app.services.pincode_service import PincodeCache, PostalApiError, get_pincode_details
from app.services.sql_service import generate_sql_from_jsonl, normalise_post_offices


PROCESSING_LOCK = asyncio.Lock()


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def _job_directory(job_id):
    return config.JOB_FOLDER / job_id


def _status_path(job_id):
    return _job_directory(job_id) / "status.json"


def write_job_status(job_identifier, **changes):
    job_directory = _job_directory(job_identifier)
    job_directory.mkdir(parents=True, exist_ok=True)
    status_path = _status_path(job_identifier)
    status = {}
    if status_path.exists():
        status = json.loads(status_path.read_text(encoding="utf-8"))
    status.update(changes)
    status["updated_at"] = _timestamp()

    temporary_path = status_path.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary_path.replace(status_path)
    return status


def create_job(job_id, source_filename):
    now = _timestamp()
    return write_job_status(
        job_id,
        job_id=job_id,
        status="queued",
        source_filename=source_filename,
        created_at=now,
        processed_pincodes=0,
    )


def read_job_status(job_id):
    status_path = _status_path(job_id)
    if not status_path.is_file():
        return None
    return json.loads(status_path.read_text(encoding="utf-8"))


async def _fetch_one(pincode, client, cache, semaphore):
    async with semaphore:
        try:
            return pincode, await get_pincode_details(
                pincode, client=client, cache=cache
            ), None
        except PostalApiError as error:
            return pincode, [], str(error)


async def process_job(job_id, upload_path, limit=None, start_row=2, end_row=None):
    upload_path = Path(upload_path)
    job_directory = _job_directory(job_id)
    failures = []
    missing_pincodes = []
    total_records = 0
    warnings = {"truncated_areas": 0, "duplicate_records_removed": 0}
    records_path = job_directory / "collapsed_records.jsonl"

    async with PROCESSING_LOCK:
        cache = None
        try:
            write_job_status(job_id, status="processing", phase="reading_upload")
            file_result = await asyncio.to_thread(
                extract_pincodes,
                upload_path,
                start_row=start_row,
                end_row=end_row,
            )
            available_pincodes = file_result["pincodes"]
            if not available_pincodes:
                raise ValueError("The first column contains no valid six-digit pincodes")
            pincodes = available_pincodes[:limit] if limit is not None else available_pincodes

            write_job_status(
                job_id,
                phase="fetching_post_offices",
                total_rows=file_result["total_pincodes"],
                available_unique_pincodes=len(available_pincodes),
                selected_unique_pincodes=len(pincodes),
                requested_limit=limit,
                start_row=start_row,
                end_row=end_row,
                invalid_pincodes_count=len(file_result["invalid_pincodes"]),
            )

            cache = PincodeCache()
            semaphore = asyncio.Semaphore(config.POSTAL_API_CONCURRENCY)
            limits = httpx.Limits(
                max_connections=config.POSTAL_API_CONCURRENCY,
                max_keepalive_connections=config.POSTAL_API_CONCURRENCY,
            )
            with records_path.open("w", encoding="utf-8", newline="\n") as records_file:
                async with httpx.AsyncClient(
                    timeout=config.POSTAL_API_TIMEOUT_SECONDS,
                    follow_redirects=True,
                    limits=limits,
                ) as client:
                    for start in range(0, len(pincodes), config.POSTAL_API_BATCH_SIZE):
                        chunk = pincodes[start : start + config.POSTAL_API_BATCH_SIZE]
                        results = await asyncio.gather(
                            *(
                                _fetch_one(pincode, client, cache, semaphore)
                                for pincode in chunk
                            )
                        )
                        for pincode, records, error in results:
                            if error:
                                failures.append({"pincode": pincode, "error": error})
                                continue
                            if not records:
                                missing_pincodes.append(pincode)
                                continue

                            normalised, record_warnings = normalise_post_offices(records)
                            for record in normalised:
                                records_file.write(
                                    json.dumps(record, ensure_ascii=False) + "\n"
                                )
                                total_records += 1
                            for key in warnings:
                                warnings[key] += record_warnings[key]

                        records_file.flush()
                        write_job_status(
                            job_id,
                            processed_pincodes=min(start + len(chunk), len(pincodes)),
                            fetched_records=total_records,
                            failed_pincodes_count=len(failures),
                            not_found_pincodes_count=len(missing_pincodes),
                        )

            write_job_status(job_id, phase="generating_sql")
            sql_result = await asyncio.to_thread(
                generate_sql_from_jsonl,
                records_path,
                job_directory,
                f"bringex_pincodes_{job_id}.sql",
                warnings,
            )

            report = {
                "invalid_pincodes": file_result["invalid_pincodes"],
                "not_found_pincodes": missing_pincodes,
                "failed_pincodes": failures,
            }
            report_filename = "processing_report.json"
            with (job_directory / report_filename).open("w", encoding="utf-8") as report_file:
                json.dump(report, report_file, ensure_ascii=False, indent=2)

            write_job_status(
                job_id,
                status="completed",
                phase="completed",
                completed_at=_timestamp(),
                processed_pincodes=len(pincodes),
                total_records=sql_result["total_records"],
                total_batches=sql_result["total_batches"],
                truncated_areas=sql_result["truncated_areas"],
                duplicate_records_removed=sql_result["duplicate_records_removed"],
                sql_filename=sql_result["filename"],
                report_filename=report_filename,
            )
        except Exception as error:
            write_job_status(
                job_id,
                status="failed",
                phase="failed",
                failed_at=_timestamp(),
                error=str(error),
            )
        finally:
            if cache:
                cache.close()
            records_path.unlink(missing_ok=True)
            upload_path.unlink(missing_ok=True)
