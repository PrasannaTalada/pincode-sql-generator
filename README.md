
# Pincode SQL Generator

A Python Flask application that reads Indian pincodes from Excel or CSV files, retrieves post-office details using the India Post Pincode API, and generates PostgreSQL-compatible SQL files.

## Features

- Upload Excel (.xlsx, .xls) and CSV files.
- Extract and validate Indian six-digit pincodes.
- Remove duplicate pincodes.
- Fetch all post offices for each valid pincode.
- Generate PostgreSQL INSERT statements.
- Split SQL statements into batches of 5,000 records.
- Download the generated SQL file.

## Technology Stack

- Python
- Flask
- Pandas
- Requests
- PostgreSQL

## Project Structure

```text
pincode-sql-generator/
├── app/
│   ├── routes/
│   ├── services/
│   └── utils/
├── tests/
├── uploads/
├── generated/
├── config.py
├── run.py
├── requirements.txt
├── .env.example
└── README.md
```

## Prerequisites

- Python 3.10 or later
- pip

## Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_ORGANIZATION/pincode-sql-generator.git
cd pincode-sql-generator
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

## Run the Application

```bash
python run.py
```

The application runs at:

http://127.0.0.1:5000

## API Endpoints

### Health Check

GET /

### Upload Excel or CSV

POST /upload

Form-data:

- Key: file
- Value: Excel or CSV file

### Download SQL

GET /download/<filename>

## SQL Output

The generated SQL files contain:

- PostgreSQL table creation statement.
- INSERT statements.
- Batches of up to 5,000 post-office records.
- Duplicate protection using ON CONFLICT DO NOTHING.

## Testing

Run the test scripts from the project root:

```bash
python tests/test_file_service.py
python tests/test_api.py
python tests/test_sql.py
```

## Configuration

Application configuration is managed through environment variables.

See `.env.example` for available settings.

Do not commit your `.env` file or sensitive credentials.

## License

Add your organization's chosen license before public distribution.
