
from fastapi import FastAPI

from app.routes.upload_routes import router


app = FastAPI(
    title="Bringex Pincode SQL Generator",
    version="2.0.0",
    description=(
        "Reads pincodes from CSV/Excel, fetches India Post office data, and "
        "generates idempotent PostgreSQL for the Bringex schema."
    ),
)
app.include_router(router)


def create_app() -> FastAPI:
    """Compatibility helper for callers that previously used the Flask factory."""
    return app
