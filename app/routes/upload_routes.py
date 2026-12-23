
import os
import time
import uuid

from flask import (
    Blueprint,
    request,
    jsonify,
    send_from_directory,
    url_for
)

from werkzeug.utils import secure_filename

import config

from app.services.file_service import extract_pincodes
from app.services.pincode_service import get_pincode_details
from app.services.sql_service import generate_sql


upload_bp = Blueprint("upload", __name__)


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in config.ALLOWED_EXTENSIONS
    )


@upload_bp.route("/", methods=["GET"])
def home():
    return jsonify({
        "success": True,
        "message": "Pincode SQL Generator API is running"
    })


@upload_bp.route("/upload", methods=["POST"])
def upload_file():
    """
    Upload Excel or CSV and generate PostgreSQL SQL.
    ---
    tags:
      - Pincode Generator
    consumes:
      - multipart/form-data
    parameters:
      - in: formData
        name: file
        type: file
        required: true
        description: Upload an Excel or CSV file containing pincodes.
    responses:
      200:
        description: SQL file generated successfully.
        schema:
          type: object
          properties:
            success:
              type: boolean
            message:
              type: string
            total_pincodes:
              type: integer
            unique_pincodes:
              type: integer
            total_post_office_records:
              type: integer
            total_batches:
              type: integer
            sql_filename:
              type: string
            download_url:
              type: string
      400:
        description: Invalid file or missing file.
      502:
        description: Unable to fetch post-office records.
      500:
        description: Internal server error.
    """

    if "file" not in request.files:
        return jsonify({
            "success": False,
            "message": "Please select a file."
        }), 400

    file = request.files["file"]

    if not file.filename:
        return jsonify({
            "success": False,
            "message": "No file selected."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "message": "Only XLSX, XLS and CSV files are allowed."
        }), 400

    extension = file.filename.rsplit(".", 1)[1].lower()
    unique_filename = f"{uuid.uuid4().hex}.{extension}"

    file_path = os.path.join(
        config.UPLOAD_FOLDER,
        unique_filename
    )

    try:
        # 1. Save uploaded file
        file.save(file_path)

        # 2. Extract unique pincodes
        file_result = extract_pincodes(file_path)
        pincodes = file_result["pincodes"]

        if not pincodes:
            return jsonify({
                "success": False,
                "message": "No valid pincodes found.",
                "invalid_pincodes": file_result.get(
                    "invalid_pincodes", []
                )
            }), 400

        # 3. Fetch post-office records
        all_records = []
        failed_pincodes = []

        for index, pincode in enumerate(pincodes, start=1):

            print(
                f"Fetching {index}/{len(pincodes)}: {pincode}"
            )

            try:
                records = get_pincode_details(pincode)
                all_records.extend(records)

            except Exception as error:
                print(f"Failed pincode {pincode}: {error}")

                failed_pincodes.append({
                    "pincode": pincode,
                    "error": str(error)
                })

            if index < len(pincodes):
                time.sleep(0.2)

        if not all_records:
            return jsonify({
                "success": False,
                "message": "No post-office records could be fetched.",
                "failed_pincodes": failed_pincodes
            }), 502

        # 4. Generate SQL
        sql_result = generate_sql(
            all_records,
            config.GENERATED_FOLDER
        )

        # 5. Return processing summary
        return jsonify({
            "success": True,
            "message": "SQL file generated successfully.",
            "total_pincodes": file_result["total_pincodes"],
            "unique_pincodes": len(pincodes),
            "total_post_office_records": sql_result["total_records"],
            "total_batches": sql_result["total_batches"],
            "invalid_pincodes": file_result.get(
                "invalid_pincodes", []
            ),
            "failed_pincodes": failed_pincodes,
            "sql_filename": sql_result["filename"],
            "download_url": url_for(
                "upload.download_sql",
                filename=sql_result["filename"],
                _external=True
            )
        })

    except Exception as error:
        print(f"Processing error: {error}")

        return jsonify({
            "success": False,
            "message": "An error occurred while processing the file.",
            "error": str(error)
        }), 500

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)


@upload_bp.route("/download/<filename>", methods=["GET"])
def download_sql(filename):
    return send_from_directory(
        config.GENERATED_FOLDER,
        filename,
        as_attachment=True
    )
