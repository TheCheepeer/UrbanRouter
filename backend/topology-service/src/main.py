from fastapi import FastAPI
from src.core.config import settings

app_kwargs = {
    "title": "UrbanRouter API",
    "description": "API for the UrbanRouter collaborative urbanism platform",
    "version": "1.0.0"
}

if settings.ENVIRONMENT == "production":
    app_kwargs["docs_url"] = None
    app_kwargs["redoc_url"] = None
    app_kwargs["openapi_url"] = None

app = FastAPI(**app_kwargs)

@app.get("/")
def read_root():
    return {"message": "Welcome to UrbanRouter API"}
