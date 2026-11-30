import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.api_router import api_router
from app.loader import close_application, load_application
from app.models.graph_manager import graph_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await asyncio.to_thread(load_application)
        graph_manager.load_graph()
        yield
    finally:
        await asyncio.to_thread(close_application)


app = FastAPI(lifespan=lifespan)
app.include_router(api_router, prefix="/api/v1")
