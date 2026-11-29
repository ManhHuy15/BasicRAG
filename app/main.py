import asyncio
import logging
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import (
    chat_controller,
    knowledge_controller,
    training_controller,
)
from core.config import get_settings
from core.db import init_database
from core.exception_handlers import register_exception_handlers
from dependencies import get_db_engine, get_vector_store
from dto.response import BaseResponse, HealthData

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_database(get_db_engine())
    get_vector_store()
    logger.info("Connected to vector database, ready to serve")

    yield

    await get_db_engine().dispose()
    logger.info("Database connections closed, shutdown complete")


app = FastAPI(
    title="RAG AI Service",
    description="Reusable RAG, Chunking, and Embedding microservice",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.is_dev else None,
    redoc_url="/redoc" if settings.is_dev else None,
    openapi_url="/openapi.json" if settings.is_dev else None,
)

# Configure CORS from CORS_ORIGINS environment variable
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Wrap all errors in the standard BaseResponse envelope instead of raw {"detail": ...}
register_exception_handlers(app)

app.include_router(training_controller.router)
app.include_router(knowledge_controller.router)
app.include_router(chat_controller.router)


@app.get("/", response_model=BaseResponse[HealthData], tags=["Health"])
async def root():
    return BaseResponse[HealthData](
        message=f"{app.title} is running normally.",
        data=HealthData(service=app.title, version=app.version),
    )


if __name__ == "__main__":
    config = uvicorn.Config("main:app", host="127.0.0.1", port=8000)
    server = uvicorn.Server(config)

    if sys.platform == "win32":
        # On Windows, uvicorn hardcodes ProactorEventLoop when run directly (see
        # uvicorn/loops/asyncio.py), which is incompatible with psycopg3 async.
        # Because uvicorn passes loop_factory explicitly, asyncio.set_event_loop_policy()
        # has no effect — so we invoke asyncio.run with SelectorEventLoop directly.
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        # Linux/Docker does not use ProactorEventLoop and runs normally.
        server.run()
