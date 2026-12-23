# Bringex Pincode SQL Generator

A FastAPI utility that reads Indian pincodes from the first column of an Excel or CSV file,
fetches post-office data from `api.postalpincode.in`, and creates idempotent PostgreSQL for
the existing Bringex `countries`, `states`, `cities`, and `pincodes` tables.

For a one-time full-country import, prefer the Department of Posts bulk directory published on
India's Open Government Data portal. One bulk download is faster and more reliable than one HTTP
request per pincode. This API workflow is most useful when the supplied file is authoritative,
when the lead specifically requires API enrichment, or for later incremental refreshes.

## Why it works this way

- `POST /upload` returns the completed SQL script directly as a file attachment.
- API concurrency, delay, timeout, and retries are configurable to protect the third-party API.
- Successful API responses are cached in SQLite, so a retry or later upload does not repeat them.
- Invalid, not-found, and failed pincodes are excluded from the generated SQL and retained in the
  generator's internal processing report.
- SQL uses transactions containing up to 5,000 individual pincode/area records.
- Duplicate pincode/area/state/city combinations are removed before SQL generation and checked
  again against existing database rows with `WHERE NOT EXISTS`.
- It inserts missing India states and districts (as cities) before inserting pincodes.
- It does not create an unrelated `post_offices` table.

## Bringex schema requirement

The generator creates one row for every distinct area returned by the API. The backend migration
must therefore remove the current unique constraint on `pincodes.pincode` before running the
generated file. The SQL does not use `ON CONFLICT (pincode)`; it prevents duplicates by checking
the complete pincode, area, state and city combination with `WHERE NOT EXISTS`.

For database-level protection against concurrent or repeated imports, a composite unique index on
`(pincode, area, state_id, city_id)` is safer than having no uniqueness rule at all. The generated
SQL does not require that composite index.

The API's `District` field is used as the Bringex city name. Longitude and latitude are set to
`0`, matching the current Bringex seed script, because the selected API does not provide
coordinates.

## Setup

Requires Python 3.12. The version is pinned in `pyproject.toml` to match Vercel's runtime.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```

Open Swagger UI at <http://127.0.0.1:8000/docs>.

## Vercel deployment

The Vercel entrypoint is explicitly configured as `main:app` in `pyproject.toml`. Set the Vercel
project's Root Directory to the `pincode-sql-generator` folder, then redeploy. Runtime files are
written under `/tmp/pincode-sql-generator` on Vercel and remain under the project folder locally.

`vercel.json` configures the function's maximum duration to 300 seconds. Keep uploaded row ranges
small enough to finish within the duration allowed by your Vercel plan.

## Workflow

1. Create an XLSX, XLS, or CSV file with a header and pincodes in its first column.
2. Send it as multipart form-data field `file` to `POST /upload`. Optionally include a positive
   integer form field named `limit` to process only the first N unique valid pincodes.
   Use `start_row` and `end_row` for an inclusive Excel/CSV row-number range. Row 1 is the header,
   so the first data row is row 2. `start_row` defaults to 2 and `end_row` is optional.
   Set `response_mode` to `file` (default) for an attachment or `text` to display the SQL directly
   in the HTTP response body.
3. Keep the request open while the pincodes are processed.
4. Save the HTTP 200 response body, which is the generated `.sql` file.

Example:

```powershell
curl.exe -F "file=@pincodes.xlsx" -o bringex_pincodes.sql http://127.0.0.1:8000/upload
```

Generate SQL for only the first 5,000 unique valid pincodes:

```powershell
curl.exe -F "file=@pincodes.xlsx" -F "limit=5000" -o bringex_pincodes.sql http://127.0.0.1:8000/upload
```

Generate SQL from visible Excel rows 5,002 through 10,001 inclusive:

```powershell
curl.exe -F "file=@pincodes.xlsx" -F "start_row=5002" -F "end_row=10001" -o bringex_pincodes.sql http://127.0.0.1:8000/upload
```

Display the SQL directly in the terminal or Postman response body:

```powershell
curl.exe -F "file=@pincodes.xlsx" -F "limit=10" -F "response_mode=text" http://127.0.0.1:8000/upload
```

## Configuration

| Variable | Default | Purpose |
| --- | ---: | --- |
| `MAX_FILE_SIZE_MB` | `20` | Maximum upload size |
| `SQL_BATCH_SIZE` | `5000` | Rows per pincode transaction |
| `POSTAL_API_TIMEOUT_SECONDS` | `30` | Request timeout |
| `POSTAL_API_MAX_RETRIES` | `4` | Attempts for transient failures |
| `POSTAL_API_CONCURRENCY` | `5` | Maximum simultaneous requests |
| `POSTAL_API_BATCH_SIZE` | `250` | Pincodes processed before progress is persisted |
| `POSTAL_API_REQUEST_DELAY_SECONDS` | `0.1` | Delay applied before each API request |

Keep concurrency conservative unless the API provider publishes a rate limit that permits more.

## Tests

```powershell
pytest -q
```

## Production note

The direct download response is suitable for this internal utility, but the HTTP client, reverse
proxy, and server must all allow a long request for very large sheets. If processing takes hours,
a durable worker queue plus object-storage download is safer. The generated SQL should be reviewed
and run first in staging with PostgreSQL monitoring enabled.
