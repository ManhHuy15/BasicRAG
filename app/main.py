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
    logger.info("Da ket noi database vector, san sang phuc vu")

    yield

    await get_db_engine().dispose()
    logger.info("Da dong ket noi database, tat an toan")


app = FastAPI(
    title="RAG AI Service",
    description="API xử lý RAG, Chunking và Embedding dùng chung cho hệ thống",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.is_dev else None,
    redoc_url="/redoc" if settings.is_dev else None,
    openapi_url="/openapi.json" if settings.is_dev else None,
)

# Cấu hình CORS theo biến môi trường CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mọi lỗi cũng trả về đúng vỏ BaseResponse, không còn {"detail": ...} lạc lõng
register_exception_handlers(app)

app.include_router(training_controller.router)
app.include_router(knowledge_controller.router)
app.include_router(chat_controller.router)


@app.get("/", response_model=BaseResponse[HealthData], tags=["Health"])
async def root():
    return BaseResponse[HealthData](
        message=f"{app.title} đang hoạt động bình thường!",
        data=HealthData(service=app.title, version=app.version),
    )


if __name__ == "__main__":
    config = uvicorn.Config("main:app", host="127.0.0.1", port=8000)
    server = uvicorn.Server(config)

    if sys.platform == "win32":
        # Trên Windows, uvicorn HARD-CODE ProactorEventLoop khi không chạy qua
        # subprocess (xem uvicorn/loops/asyncio.py) — mà psycopg3 async KHÔNG chạy
        # được với loop này. Vì uvicorn truyền loop_factory tường minh nên
        # asyncio.set_event_loop_policy() hoàn toàn VÔ TÁC DỤNG.
        # Cách duy nhất: tự gọi asyncio.run với loop_factory của mình.
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        # Linux/Docker không có ProactorEventLoop nên chạy bình thường.
        server.run()
