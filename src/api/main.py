from fastapi import FastAPI

from src.api.routes import router

app = FastAPI(
    title="Intelligent Document Processing API",
    description="API for the local AI-powered IDP system.",
    version="0.1.0"
)

app.include_router(router)
