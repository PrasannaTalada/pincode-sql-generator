
import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

IS_VERCEL = os.getenv("VERCEL") == "1"
DEFAULT_RUNTIME_DIR = Path("/tmp/pincode-sql-generator") if IS_VERCEL else BASE_DIR
RUNTIME_DIR = Path(os.getenv("PINCODE_RUNTIME_DIR", str(DEFAULT_RUNTIME_DIR)))

APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
APP_PORT = int(os.getenv("APP_PORT", "8000"))
DEBUG = os.getenv("DEBUG", "false").lower() == "true"

UPLOAD_FOLDER = RUNTIME_DIR / "uploads"
GENERATED_FOLDER = RUNTIME_DIR / "generated"
JOB_FOLDER = GENERATED_FOLDER / "jobs"
CACHE_DATABASE = RUNTIME_DIR / "pincode_cache.sqlite3"

ALLOWED_EXTENSIONS = {"xlsx", "xls", "csv"}
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "20"))
MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024

POSTAL_API_BASE_URL = os.getenv(
    "POSTAL_API_BASE_URL", "https://api.postalpincode.in/pincode"
).rstrip("/")
POSTAL_API_TIMEOUT_SECONDS = float(os.getenv("POSTAL_API_TIMEOUT_SECONDS", "30"))
POSTAL_API_MAX_RETRIES = int(os.getenv("POSTAL_API_MAX_RETRIES", "4"))
POSTAL_API_CONCURRENCY = max(1, int(os.getenv("POSTAL_API_CONCURRENCY", "5")))
POSTAL_API_BATCH_SIZE = max(1, int(os.getenv("POSTAL_API_BATCH_SIZE", "250")))
POSTAL_API_REQUEST_DELAY_SECONDS = max(
    0.0, float(os.getenv("POSTAL_API_REQUEST_DELAY_SECONDS", "0.1"))
)

SQL_BATCH_SIZE = max(1, int(os.getenv("SQL_BATCH_SIZE", "5000")))
AREA_MAX_LENGTH = 200

for folder in (UPLOAD_FOLDER, GENERATED_FOLDER, JOB_FOLDER):
    folder.mkdir(parents=True, exist_ok=True)
