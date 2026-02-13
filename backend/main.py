"""Aetharis application factory."""

from fastapi import FastAPI

from backend.api.v1.auth import router as auth_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Aetharis",
        description="Modular space operations platform",
        version="0.2.0",
    )

    app.include_router(auth_router, prefix="/api/v1")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
